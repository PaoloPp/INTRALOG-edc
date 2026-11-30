"""Validate and explicitly import INTRALOG JSON datasets using only the stdlib.

Import is a dry run unless --write is supplied. Source bytes, including units,
extensions and timestamp offsets, are retained without normalization.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
ASSET_ID = re.compile(r"intralog-[a-z0-9]+(?:-[a-z0-9]+)*\Z")
FILENAME = re.compile(r"intralog_[a-z0-9_]+\.json\Z")
TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]+)?(?:[Zz]|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])\Z"
)


class ValidationError(ValueError):
    """The input or asset configuration is not safe to import."""


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValidationError(f"Duplicate JSON property: {key}")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValidationError(f"Non-finite JSON number: {value}")


def _decode(raw: bytes):
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object,
                          parse_constant=_invalid_constant)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValidationError(f"Expected UTF-8 JSON: {exc}") from exc


def _finite_json(value, path="dataset"):
    if isinstance(value, float) and not math.isfinite(value):
        raise ValidationError(f"{path}: non-finite number")
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str):
                raise ValidationError(f"{path}: object keys must be strings")
            _finite_json(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _finite_json(child, f"{path}[{index}]")
    elif value is not None and not isinstance(value, (str, int, float, bool)):
        raise ValidationError(f"{path}: value is not JSON-compatible")


def _validate_schema(value, schema, path):
    """Implement the JSON Schema keywords used by the shipped record schema.

    Unknown assertion keywords fail closed so editing the schema cannot silently
    weaken validation. This is deliberately not a general JSON Schema engine.
    """
    supported = {"$schema", "$id", "title", "description", "type", "required",
                 "properties", "additionalProperties", "minLength", "pattern",
                 "format", "items", "uniqueItems"}
    unsupported = set(schema) - supported
    if unsupported:
        raise ValidationError(f"Unsupported schema keywords: {sorted(unsupported)}")
    types = {"object": dict, "array": list, "string": str, "boolean": bool}
    kind = schema.get("type")
    if kind is not None and kind not in types:
        raise ValidationError(f"Unsupported schema type: {kind}")
    if kind and not isinstance(value, types[kind]):
        raise ValidationError(f"{path}: expected {kind}")
    if isinstance(value, dict):
        missing = set(schema.get("required", [])) - set(value)
        if missing:
            raise ValidationError(f"{path}: missing fields {', '.join(sorted(missing))}")
        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False and set(value) - set(properties):
            raise ValidationError(f"{path}: unexpected fields")
        for key, child_schema in properties.items():
            if key in value:
                _validate_schema(value[key], child_schema, f"{path}.{key}")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0) or (
            schema.get("minLength", 0) and not value.strip()
        ):
            raise ValidationError(f"{path}: empty string")
        if "pattern" in schema and re.fullmatch(schema["pattern"], value) is None:
            raise ValidationError(f"{path}: invalid format")
        if schema.get("format") == "date-time":
            try:
                if not TIMESTAMP.fullmatch(value):
                    raise ValueError("timezone required")
                timestamp = datetime.fromisoformat(value.upper().replace("Z", "+00:00"))
                if timestamp.utcoffset() is None:
                    raise ValueError("timezone required")
            except ValueError as exc:
                raise ValidationError(f"{path}: expected ISO date-time with timezone") from exc
        elif "format" in schema:
            raise ValidationError(f"Unsupported schema format: {schema['format']}")
    if isinstance(value, list):
        if schema.get("uniqueItems"):
            serialized = [json.dumps(item, sort_keys=True) for item in value]
            if len(serialized) != len(set(serialized)):
                raise ValidationError(f"{path}: duplicate items")
        if "items" in schema:
            for index, item in enumerate(value):
                _validate_schema(item, schema["items"], f"{path}[{index}]")


def validate_records(records, *, category=None, schema=None):
    """Validate a nonempty, homogeneous dataset without modifying its records."""
    if schema is None:
        schema = _decode((ROOT / "config/intralog-record.schema.json").read_bytes())
    if not isinstance(records, list) or not records:
        raise ValidationError("Dataset must be a nonempty JSON list")
    _finite_json(records)
    seen = set()
    for index, record in enumerate(records):
        _validate_schema(record, schema, f"record[{index}]")
        if record["record_id"] in seen:
            raise ValidationError(f"Duplicate record_id: {record['record_id']}")
        seen.add(record["record_id"])
        if category is not None and record["category"] != category:
            raise ValidationError(f"record[{index}]: category must be {category}")
    if len({r["category"] for r in records}) != 1:
        raise ValidationError("Do not mix categories within a dataset")
    if len({r["synthetic"] for r in records}) != 1:
        raise ValidationError("Do not mix synthetic and operational records")
    return {"record_count": len(records), "synthetic": records[0]["synthetic"],
            "category": records[0]["category"]}


def validate_dataset(raw: bytes, *, category=None, schema=None):
    """Return metadata computed from the exact validated source bytes."""
    summary = validate_records(_decode(raw), category=category, schema=schema)
    return {**summary, "size_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def _project_file(root, relative):
    path = root / relative
    if path.is_symlink() or path.resolve() != path:
        raise ValidationError(f"Symlinks are not supported for project files: {relative}")
    if not path.resolve().is_relative_to(root):
        raise ValidationError(f"Path escapes the project: {relative}")
    return path


def _load_asset(root, asset_id):
    if not ASSET_ID.fullmatch(asset_id):
        raise ValidationError("Invalid INTRALOG asset ID")
    manifest_path = _project_file(root, "config/edc-assets.json")
    manifest_bytes = manifest_path.read_bytes()
    manifest = _decode(manifest_bytes)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("assets"), list):
        raise ValidationError("Invalid asset manifest")
    ids, filenames = set(), set()
    selected = None
    for asset in manifest["assets"]:
        if not isinstance(asset, dict):
            raise ValidationError("Invalid manifest asset")
        identifier, filename = asset.get("asset_id"), asset.get("filename")
        if not isinstance(identifier, str) or not ASSET_ID.fullmatch(identifier):
            raise ValidationError("Invalid manifest asset ID")
        if not isinstance(filename, str) or not FILENAME.fullmatch(filename):
            raise ValidationError("Invalid manifest dataset filename")
        if identifier in ids or filename in filenames:
            raise ValidationError("Duplicate asset ID or dataset filename in manifest")
        ids.add(identifier)
        filenames.add(filename)
        if identifier == asset_id:
            selected = asset
    if selected is None:
        raise ValidationError(f"Unknown asset: {asset_id}")
    target = _project_file(root, "data/intralog/" + selected["filename"])
    return manifest_path, manifest_bytes, manifest, selected, target


def _stage(path, raw, mode):
    """Write and fsync beside the destination; never truncate an active file."""
    descriptor, filename = tempfile.mkstemp(prefix=".intralog-", dir=path.parent)
    staged = Path(filename)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            os.fchmod(stream.fileno(), mode)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return staged
    except BaseException:
        staged.unlink(missing_ok=True)
        raise


def _replace_pair(dataset, raw, manifest, manifest_raw):
    """Prepare all bytes first; roll back dataset on a manifest replace error.

    Two filenames cannot be replaced atomically together. A process/host crash
    between replacements may leave a hash mismatch; see pipeline/README.md.
    """
    staged = []
    old_exists = dataset.exists()
    try:
        old_dataset = _stage(dataset, dataset.read_bytes(), dataset.stat().st_mode & 0o777) if old_exists else None
        if old_dataset:
            staged.append(old_dataset)
        new_dataset = _stage(dataset, raw, dataset.stat().st_mode & 0o777 if old_exists else 0o600)
        staged.append(new_dataset)
        new_manifest = _stage(manifest, manifest_raw, manifest.stat().st_mode & 0o777)
        staged.append(new_manifest)
        os.replace(new_dataset, dataset)
        try:
            os.replace(new_manifest, manifest)
        except BaseException:
            try:
                if old_dataset:
                    os.replace(old_dataset, dataset)
                else:
                    dataset.unlink()
            except OSError as rollback_error:
                if old_dataset:
                    staged.remove(old_dataset)
                raise OSError(
                    f"Import rollback failed; keep services stopped. Previous dataset: {old_dataset}"
                ) from rollback_error
            raise
    finally:
        for path in staged:
            path.unlink(missing_ok=True)


@contextmanager
def _import_lock(root):
    imports = _project_file(root, "imports")
    imports.mkdir(exist_ok=True)
    lock = imports / ".intralog-import.lock"
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise ValidationError("Another import is active; inspect imports/.intralog-import.lock before retrying") from exc
    try:
        yield
    finally:
        lock.rmdir()


def import_dataset(source, asset_id, description, *, root=ROOT, write=False):
    """Validate and describe an import; mutate only with explicit write=True."""
    root = Path(root).resolve()
    if not isinstance(description, str) or not description.strip():
        raise ValidationError("An explicit nonempty dataset description is required")
    if not ASSET_ID.fullmatch(asset_id):
        raise ValidationError("Invalid INTRALOG asset ID")
    raw = Path(source).read_bytes()
    schema = _decode(_project_file(root, "config/intralog-record.schema.json").read_bytes())
    summary = validate_dataset(raw, category=asset_id.removeprefix("intralog-"), schema=schema)

    def prepare_import():
        manifest_path, before, manifest, asset, target = _load_asset(root, asset_id)
        asset.update({key: summary[key] for key in ("record_count", "synthetic", "size_bytes", "sha256")})
        asset["description"] = description.strip()
        encoded = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        return manifest_path, before, encoded, target

    if write:
        with _import_lock(root):
            manifest_path, before, encoded, target = prepare_import()
            if manifest_path.read_bytes() != before:
                raise ValidationError("Manifest changed during import; retry with current metadata")
            _replace_pair(target, raw, manifest_path, encoded)
    else:
        prepare_import()
    return {"asset_id": asset_id, "description": description.strip(), **summary, "written": write}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Project directory (default: this checkout)")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="Validate JSON without changing any files")
    validate.add_argument("source", type=Path)
    validate.add_argument("--asset", help="Check category against a known asset ID")
    ingest = commands.add_parser("import", help="Preview metadata; --write explicitly replaces the local dataset")
    ingest.add_argument("source", type=Path)
    ingest.add_argument("--asset", required=True)
    ingest.add_argument("--description", required=True, help="Description matching the imported data and its provenance")
    ingest.add_argument("--write", action="store_true", help="Replace dataset and manifest; stop services first")
    args = parser.parse_args(argv)
    try:
        if args.command == "import":
            result = import_dataset(args.source, args.asset, args.description, root=args.root, write=args.write)
        else:
            root = args.root.resolve()
            if args.asset:
                _load_asset(root, args.asset)
            schema = _decode(_project_file(root, "config/intralog-record.schema.json").read_bytes())
            result = validate_dataset(args.source.read_bytes(),
                category=args.asset.removeprefix("intralog-") if args.asset else None, schema=schema)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValidationError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
