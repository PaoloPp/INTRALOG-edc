"""INTRALOG record views. Call only with authorized Provider or verified Consumer data.

This renderer does not read dataset contents, negotiate, transfer, or authorize access.
It reads public dataset labels from the asset manifest; illustrations are decorative.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IMAGE_DIR = ROOT / 'assets' / 'records'
ASSET_ID = 'intralog-missioni-agv'


def _category_labels():
    try:
        manifest = json.loads((ROOT.parent / 'config/edc-assets.json').read_text(encoding='utf-8'))
        return {entry['asset_id']: entry.get('label') or entry['asset_id']
                for entry in manifest['assets']}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


CATEGORY_LABELS = _category_labels()


def safe(value):
    return html.escape(str(value), quote=True)


FIELD_LABELS = {
    'record_id': 'Identificativo record', 'title': 'Titolo', 'category': 'Categoria',
    'description': 'Descrizione', 'site_id': 'Stabilimento', 'area_id': 'Area',
    'resource_id': 'Risorsa', 'status': 'Stato', 'observed_at': 'Data e ora di osservazione',
    'source_system': 'Sistema sorgente', 'measurements': 'Misure e indicatori',
    'origin': 'Origine', 'destination': 'Destinazione', 'related_record_ids': 'Record correlati',
    'data_quality': 'Qualità dei dati', 'synthetic': 'Dato sintetico',
    'value': 'Valore', 'unit': 'Unità', 'quality': 'Qualità', 'completeness': 'Completezza',
    'validated': 'Validato', 'validation_status': 'Stato della validazione',
    'location_id': 'Ubicazione', 'zone': 'Zona', 'coordinates': 'Coordinate',
}


def field_label(key):
    return FIELD_LABELS.get(str(key), str(key).replace('_', ' ').capitalize())


def display_value(value):
    """Readable scalar values without erasing zero, False, or missing values."""
    if value is None or value == '':
        return 'Non disponibile'
    if isinstance(value, bool):
        return 'Sì' if value else 'No'
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def render_value(value):
    """Retain nested keys and units; no inferred or fabricated operational values."""
    if isinstance(value, dict):
        if not value:
            return '<span class="record-missing">Non disponibile</span>'
        return '<dl class="nested-facts">' + ''.join(
            f'<div><dt>{safe(field_label(key))}</dt><dd>{render_value(item)}</dd></div>'
            for key, item in value.items()) + '</dl>'
    if isinstance(value, list):
        if not value:
            return '<span class="record-missing">Nessun valore indicato</span>'
        return '<ul class="record-values">' + ''.join(
            '<li>' + render_value(item) + '</li>' for item in value) + '</ul>'
    return safe(display_value(value))


def _facts(obj, keys):
    return '<dl class="record-facts">' + ''.join(
        f'<div><dt>{safe(field_label(key))}</dt><dd>{render_value(obj.get(key))}</dd></div>'
        for key in keys) + '</dl>'


def _head(title):
    return f'''<!doctype html><html lang="it"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark">
<title>{safe(title)} · INTRALOG Data Space</title>
<link rel="icon" href="/assets/intralog-mark.svg" type="image/svg+xml">
<link rel="stylesheet" href="/portal.css"><link rel="stylesheet" href="/style.css"></head>'''


def _brand(href='/'):
    return f'''<a class="portal-brand" href="{safe(href)}" aria-label="INTRALOG Data Space">
<img class="brand-mark" src="/assets/intralog-mark.svg" alt="" width="38" height="38">
<span class="brand-words">INTRALOG<small>DATA SPACE</small></span></a>'''


def _synthetic_notice(objects):
    count = sum(obj.get('synthetic') is True for obj in objects)
    if not count:
        return ''
    message = ('Questo record contiene dati sintetici per il collaudo del prototipo.'
               if len(objects) == 1 else
               f'{count} record di questo dataset contengono dati sintetici per il collaudo del prototipo.')
    return f'<p class="data-notice"><strong>Dati dimostrativi</strong><span>{message} Non rappresentano attività reali.</span></p>'


def render_gallery(objects, result):
    label = CATEGORY_LABELS.get(result['asset_id'], result['asset_id'])
    cards = []
    for index, obj in enumerate(objects):
        title = display_value(obj.get('title') or obj.get('record_id'))
        record_id = display_value(obj.get('record_id'))
        status = display_value(obj.get('status'))
        description = display_value(obj.get('description'))
        cards.append(f'''<a class="record-card" href="/record/{index}" aria-label="Apri record: {safe(title)}">
<div class="record-card-top"><span class="record-code">{safe(record_id)}</span><span class="record-status">{safe(status)}</span></div>
<div class="record-card-visual"><img src="/assets/intralog-record.svg" alt="" width="640" height="420" loading="lazy"></div>
<div class="record-card-body"><h2>{safe(title)}</h2><p>{safe(description)}</p>
<dl class="record-card-facts"><div><dt>Risorsa</dt><dd>{safe(display_value(obj.get('resource_id')))}</dd></div><div><dt>Stabilimento</dt><dd>{safe(display_value(obj.get('site_id')))}</dd></div></dl>
<span class="record-card-link">Apri il record</span></div></a>''')
    empty = '<div class="empty-state">Il dataset non contiene record.</div>' if not cards else ''
    return f'''{_head(label)}<body class="collection-page">
<a class="skip-link" href="#main">Vai ai record</a>
<header class="portal-header">{_brand()}<span class="header-descriptor">ESPLORA I DATI</span><a class="record-back" href="/">Torna all’accesso</a></header>
<main class="collection-main" id="main"><div class="collection-heading"><div><span class="overline">DATASET INTRALOG</span><h1>{safe(label)}</h1><p>Esplora i record e consulta le informazioni delle risorse e dei flussi logistici.</p></div><span class="record-count">{len(objects)} record</span></div>
{_synthetic_notice(objects)}<section class="record-grid" aria-label="Record del dataset">{''.join(cards)}{empty}</section>
<footer class="portal-footer"><span>INTRALOG Data Space · Esplorazione dei dati</span><span>Illustrazioni schematiche, senza dati operativi</span></footer></main></body></html>'''


def render_record(obj, index):
    title = display_value(obj.get('title') or obj.get('record_id'))
    known = {'record_id', 'title', 'category', 'description', 'site_id', 'area_id',
             'resource_id', 'status', 'observed_at', 'source_system', 'measurements',
             'origin', 'destination', 'related_record_ids', 'data_quality', 'synthetic'}
    extra = [key for key in obj if key not in known]
    other = ('<section class="record-section"><h2>Altri attributi</h2>' + _facts(obj, extra) + '</section>') if extra else ''
    raw = safe(json.dumps(obj, ensure_ascii=False, indent=2))
    return f'''{_head(title)}<body class="detail-page">
<a class="skip-link" href="#main">Vai alla scheda</a>
<header class="portal-header">{_brand('/gallery')}<span class="header-descriptor">SCHEDA DEL RECORD</span><a class="record-back" href="/gallery">Torna al dataset</a></header>
<main class="detail-main" id="main"><div class="record-title"><span class="overline">RECORD INTRALOGISTICO</span><h1>{safe(title)}</h1><p>{safe(display_value(obj.get('description')))}</p></div>
{_synthetic_notice([obj])}<div class="detail-layout"><aside class="record-overview"><figure class="record-illustration"><img src="/assets/intralog-record.svg" alt="Illustrazione schematica di un’unità di carico collegata a flussi di dati" width="640" height="420"><figcaption>Rappresentazione illustrativa</figcaption></figure>
<div class="record-summary"><span class="record-status">{safe(display_value(obj.get('status')))}</span>{_facts(obj, ['record_id', 'category', 'resource_id', 'site_id', 'area_id'])}</div></aside>
<div class="record-detail-content"><section class="record-section"><h2>Misure e indicatori</h2>{render_value(obj.get('measurements'))}</section>
<section class="record-section"><h2>Percorso e ubicazioni</h2><div class="record-route"><div><h3>Origine</h3>{render_value(obj.get('origin'))}</div><div><h3>Destinazione</h3>{render_value(obj.get('destination'))}</div></div></section>
<section class="record-section"><h2>Provenienza e qualità</h2>{_facts(obj, ['observed_at', 'source_system', 'synthetic', 'data_quality'])}</section>
<section class="record-section"><h2>Record correlati</h2>{render_value(obj.get('related_record_ids'))}</section>{other}
<details class="technical record-json"><summary>Visualizza il record JSON completo</summary><pre>{raw}</pre></details></div></div>
<footer class="portal-footer"><span>INTRALOG Data Space · Scheda informativa</span><span>Valori riportati dal dataset selezionato</span></footer></main></body></html>'''


# Compatibility with the existing portal import and historical /opera routes.
render_opera_in_preparazione = render_record
