"""INTRALOG imports use isolated files, never the checkout's active datasets."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from pipeline import intralog


def record(**changes):
    value = {
        "record_id": "TASK-01", "title": "Trasporto pallet", "category": "missioni-agv",
        "description": "Record sintetico di test", "site_id": "SITE-01", "area_id": "AREA-01",
        "resource_id": "AGV-01", "status": "running", "observed_at": "2026-11-30T10:30:00+01:00",
        "source_system": "FLEET_MANAGER", "measurements": {"load": {"value": 250.5, "unit": "kg"}},
        "origin": {"location_id": "LOC-01"}, "destination": {"location_id": "LINE-01"},
        "related_record_ids": ["ORDER-01"], "data_quality": {"completeness": 1.0}, "synthetic": True,
    }
    value.update(changes)
    return value


class IntralogValidationTests(unittest.TestCase):
    def test_valid_offsets_nested_units_extensions_are_preserved(self):
        records = [record(extra={"flags": [True, None], "detail": {"temperature": 23.4}})]
        before = copy.deepcopy(records)
        result = intralog.validate_records(records, category="missioni-agv")
        self.assertEqual(records, before)
        self.assertEqual(result, {"record_count": 1, "synthetic": True, "category": "missioni-agv"})

    def test_exact_byte_metadata(self):
        raw = json.dumps([record()], indent=4, ensure_ascii=False).encode("utf-8") + b"\n\n"
        result = intralog.validate_dataset(raw)
        self.assertEqual(result["size_bytes"], len(raw))
        self.assertEqual(result["sha256"], hashlib.sha256(raw).hexdigest())

    def test_empty_and_wrong_shapes(self):
        for value in ([], {}, None, [None], ["record"], [{"record_id": "A"}]):
            with self.subTest(value=value), self.assertRaises(intralog.ValidationError):
                intralog.validate_records(value)

    def test_invalid_types_and_identifiers(self):
        for changes in ({"record_id": "../secret"}, {"record_id": ""}, {"record_id": "TASK-01\n"}, {"title": " "},
                        {"measurements": []}, {"synthetic": 1}, {"related_record_ids": [1]},
                        {"related_record_ids": ["A", "A"]}, {"data_quality": None},
                        {"category": "invalid/category"}):
            with self.subTest(changes=changes), self.assertRaises(intralog.ValidationError):
                intralog.validate_records([record(**changes)])

    def test_timezone_and_calendar_validation(self):
        for stamp in ("2026-11-30T10:00:00", "2026-02-30T10:00:00Z", "2026-11-30",
                      "2026-11-30T10:00:00+25:00", "2026-11-30T10:00:00+01:60", "2026-11-30 10:00:00Z"):
            with self.subTest(stamp=stamp), self.assertRaises(intralog.ValidationError):
                intralog.validate_records([record(observed_at=stamp)])

    def test_duplicate_records_and_mixed_provenance(self):
        for values in ([record(), record()], [record(), record(record_id="B", synthetic=False)],
                       [record(), record(record_id="B", category="telemetria-amr")]):
            with self.subTest(values=values), self.assertRaises(intralog.ValidationError):
                intralog.validate_records(values)

    def test_nonfinite_and_ambiguous_json_rejected(self):
        for raw in (b'[{"record_id":"A","record_id":"B"}]', b'[NaN]', b'[Infinity]',
                    json.dumps([record(extra=1e300)]).replace("1e+300", "1e999").encode()):
            with self.subTest(raw=raw), self.assertRaises(intralog.ValidationError):
                intralog.validate_dataset(raw)

    def test_shipped_datasets_validate_and_match_manifest(self):
        manifest = json.loads((intralog.ROOT / "config/edc-assets.json").read_text())
        for asset in manifest["assets"]:
            raw = (intralog.ROOT / "data/intralog" / asset["filename"]).read_bytes()
            with self.subTest(asset=asset["asset_id"]):
                summary = intralog.validate_dataset(raw, category=asset["asset_id"].removeprefix("intralog-"))
                for key in ("record_count", "synthetic", "size_bytes", "sha256"):
                    self.assertEqual(asset[key], summary[key])


class IntralogImportTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve()
        (self.root / "config").mkdir()
        (self.root / "data/intralog").mkdir(parents=True)
        shutil.copyfile(intralog.ROOT / "config/intralog-record.schema.json",
                        self.root / "config/intralog-record.schema.json")
        self.target = self.root / "data/intralog/intralog_missioni_agv.json"
        self.old = (json.dumps([record()]) + "\n").encode()
        self.target.write_bytes(self.old)
        self.manifest = self.root / "config/edc-assets.json"
        self.asset = {"asset_id": "intralog-missioni-agv", "filename": self.target.name,
                      "label": "Missioni AGV", "description": "Demo precedente", "media_type": "application/json",
                      **{k: v for k, v in intralog.validate_dataset(self.old).items() if k != "category"}}
        self.manifest.write_text(json.dumps({"schema_version": 1, "assets": [self.asset]}))
        self.original_manifest = self.manifest.read_bytes()
        self.source = self.root / "input.json"
        self.new = (json.dumps([record(record_id="TASK-02", synthetic=False,
                                     extra={"trajectory": [[1, 2], [2, 3]]})], indent=4) + "\n\n").encode()
        self.source.write_bytes(self.new)

    def run_import(self, **kwargs):
        return intralog.import_dataset(self.source, "intralog-missioni-agv", "Dati operativi di test",
                                        root=self.root, **kwargs)

    def assert_active_unchanged(self):
        self.assertEqual(self.target.read_bytes(), self.old)
        self.assertEqual(self.manifest.read_bytes(), self.original_manifest)

    def test_dry_run_does_not_modify_files(self):
        result = self.run_import()
        self.assertFalse(result["written"])
        self.assertFalse(result["synthetic"])
        self.assert_active_unchanged()
        self.assertFalse((self.root / "imports").exists())

    def test_import_updates_exact_bytes_hash_count_description_and_provenance(self):
        result = self.run_import(write=True)
        self.assertTrue(result["written"])
        self.assertEqual(self.target.read_bytes(), self.new)
        self.assertEqual(self.source.read_bytes(), self.new)
        updated = json.loads(self.manifest.read_text())["assets"][0]
        self.assertEqual(updated["description"], "Dati operativi di test")
        self.assertEqual(updated["sha256"], hashlib.sha256(self.new).hexdigest())
        self.assertEqual(updated["size_bytes"], len(self.new))
        self.assertEqual(updated["record_count"], 1)
        self.assertFalse(updated["synthetic"])
        self.assertEqual(updated["label"], self.asset["label"])

    def test_invalid_import_leaves_input_and_active_files_unchanged(self):
        self.source.write_text(json.dumps([record(synthetic=False), record(record_id="B")]))
        before = self.source.read_bytes()
        with self.assertRaises(intralog.ValidationError):
            self.run_import(write=True)
        self.assertEqual(self.source.read_bytes(), before)
        self.assert_active_unchanged()

    def test_unknown_asset_and_invalid_ids(self):
        for identifier in ("../config", "intralog-missing", "intralog-missioni-agv/../other"):
            with self.subTest(identifier=identifier), self.assertRaises(intralog.ValidationError):
                intralog.import_dataset(self.source, identifier, "test", root=self.root, write=True)
        self.assert_active_unchanged()

    def test_wrong_category_does_not_replace_another_asset(self):
        self.source.write_text(json.dumps([record(category="telemetria-amr")]))
        with self.assertRaises(intralog.ValidationError):
            self.run_import(write=True)
        self.assert_active_unchanged()

    def test_manifest_path_traversal_rejected(self):
        self.asset["filename"] = "../../input.json"
        self.manifest.write_text(json.dumps({"assets": [self.asset]}))
        before = self.manifest.read_bytes()
        with self.assertRaises(intralog.ValidationError):
            self.run_import(write=True)
        self.assertEqual(self.manifest.read_bytes(), before)
        self.assertEqual(self.target.read_bytes(), self.old)

    def test_symlink_destination_rejected(self):
        self.target.unlink()
        self.target.symlink_to(self.source)
        with self.assertRaises(intralog.ValidationError):
            self.run_import(write=True)
        self.assertEqual(self.source.read_bytes(), self.new)
        self.assertEqual(self.manifest.read_bytes(), self.original_manifest)

    def test_staging_failure_does_not_touch_active_files(self):
        original_stage = intralog._stage
        calls = 0
        def failing_stage(*args):
            nonlocal calls
            calls += 1
            if calls == 3:
                raise OSError("simulated disk full before replacement")
            return original_stage(*args)
        with patch.object(intralog, "_stage", side_effect=failing_stage), self.assertRaises(OSError):
            self.run_import(write=True)
        self.assert_active_unchanged()
        self.assertFalse(list(self.root.rglob(".intralog-*")))

    def test_manifest_replace_failure_rolls_back_dataset(self):
        original_replace = intralog.os.replace
        def failing_replace(source, destination):
            if Path(destination) == self.manifest:
                raise OSError("simulated manifest replacement error")
            return original_replace(source, destination)
        with patch.object(intralog.os, "replace", side_effect=failing_replace), self.assertRaises(OSError):
            self.run_import(write=True)
        self.assert_active_unchanged()
        self.assertFalse(list(self.root.rglob(".intralog-*")))

    def test_existing_lock_prevents_concurrent_import(self):
        lock = self.root / "imports/.intralog-import.lock"
        lock.mkdir(parents=True)
        with self.assertRaises(intralog.ValidationError):
            self.run_import(write=True)
        self.assert_active_unchanged()
        self.assertTrue(lock.exists())

    def test_failed_rollback_preserves_recovery_copy(self):
        original_replace = intralog.os.replace
        calls = 0
        def failing_replace(source, destination):
            nonlocal calls
            calls += 1
            if calls > 1:
                raise OSError("simulated filesystem failure")
            return original_replace(source, destination)
        with patch.object(intralog.os, "replace", side_effect=failing_replace):
            with self.assertRaisesRegex(OSError, "rollback failed"):
                self.run_import(write=True)
        backups = list(self.target.parent.glob(".intralog-*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), self.old)
        self.assertEqual(self.manifest.read_bytes(), self.original_manifest)


if __name__ == "__main__":
    unittest.main()
