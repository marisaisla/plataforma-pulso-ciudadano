"""Extrae mediciones explícitas sin convertir puntajes en porcentajes."""
import json
import math
import re
import unicodedata
from datetime import date


def normalized(value):
    return ''.join(c for c in unicodedata.normalize('NFD', str(value or '').lower())
                   if unicodedata.category(c) != 'Mn')


def percentage(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) and 0 <= number <= 100 else None
    except (ValueError, TypeError):
        return None


def survey_metrics(row):
    """Only personal general-election careos and explicit question results qualify."""
    notes = row.get('notes') or ''
    try:
        detail = json.loads(notes)
    except (ValueError, TypeError):
        detail = {}
    if not isinstance(detail, dict):
        detail = {}
    kind = normalized(str(row.get('name') or '') + ' ' + str(detail.get('tipo') or ''))
    results = {normalized(k): v for k, v in detail.get('resultados', {}).items()} if isinstance(detail.get('resultados'), dict) else {}
    metrics = {}
    if ('careo' in kind or 'intencion de voto' in kind) and not any(
        word in kind for word in ('interna', 'aprobacion', 'partidista', 'sin ficha', 'dictamen')
    ):
        metrics['vote'] = percentage(row.get('profile_result_pct'))
        for key in ('aun no decide', 'indecisos', 'no sabe'):
            if key in results:
                metrics['undecided'] = percentage(results[key])
                break
        if 'undecided' not in metrics:
            match = re.search(r'\bindecisos\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*%', normalized(notes))
            if match:
                metrics['undecided'] = percentage(match[1].replace(',', '.'))
    # A dedicated survey question is required. Narrative evidence and scores are excluded.
    for token, key in (('conocimiento', 'awareness'), ('rechazo', 'rejection')):
        if token in kind and not any(word in kind for word in ('dictamen', 'puntaje', 'indice')):
            metrics[key] = percentage(row.get('profile_result_pct'))
    return {key: value for key, value in metrics.items() if value is not None}


def eligible_surveys(rows):
    eligible = []
    for raw in rows:
        row = dict(raw)
        if not all(row.get(key) for key in ('fieldwork_date', 'pollster', 'source_url', 'methodology', 'sample_size')):
            continue
        try:
            date.fromisoformat(str(row['fieldwork_date']))
        except ValueError:
            continue
        metrics = survey_metrics(row)
        if metrics:
            eligible.append((row, metrics))
    return sorted(eligible, key=lambda item: (str(item[0]['fieldwork_date']), item[0]['id']), reverse=True)
