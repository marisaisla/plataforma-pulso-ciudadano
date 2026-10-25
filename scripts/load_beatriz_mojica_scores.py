"""Transcripción de cuatro puntuaciones explícitas del dictamen; no recalifica."""
import sys
import re
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pymupdf
from services.database import connection
from services.storage import resolve_document_path


SCORES = (
    ('party_brand', 'Fortaleza partidista', 92),
    ('internal_unity', 'Unidad interna', 58),
    ('reputational_risk', 'Riesgo reputacional', 64),
    ('growth_potential', 'Potencial de crecimiento', 88),
)


def main():
    with connection() as conn:
        profile = conn.execute('SELECT id FROM profiles WHERE name=?', ('Beatriz Mojica Morga',)).fetchone()
        if not profile:
            raise RuntimeError('No se encontró el perfil de Beatriz Mojica Morga.')
        profile_id = profile['id']
        documents = conn.execute("SELECT * FROM reference_documents WHERE profile_id=? AND document_type='Dictamen de viabilidad' ORDER BY id DESC", (profile_id,)).fetchall()
        if not documents:
            raise RuntimeError('Falta el dictamen registrado.')
        document = documents[0]
        path = resolve_document_path(document['file_path'])
        with pymupdf.open(path) as pdf:
            text = pdf[4].get_text()
        if '16 de septiembre de 2026' not in text:
            raise RuntimeError('El corte del documento cambió; revisar la transcripción.')
        for code, label, score in SCORES:
            if not re.search(re.escape(label) + r'\s+\d+%\s+' + str(score) + r'\s', text):
                raise RuntimeError('No se encontró el valor esperado: ' + label)
            note = f'Transcripción literal: {label}, {score}/100. Dictamen, p. 5, corte 2026-09-16. Puntaje analítico del modelo original de 13 variables; no es porcentaje de encuesta. No se recalificó ni se adaptó el peso original.'
            conn.execute('''INSERT INTO viability_electoral_scores (profile_id,variable_code,score,notes)
                            VALUES (?,?,?,?) ON CONFLICT(profile_id,variable_code) DO NOTHING''',
                         (profile_id, code, score, note))
            conn.execute('''INSERT INTO viability_electoral_evidence
                            (profile_id,variable_code,status,evidence_note,source_label,source_url,reference_date)
                            VALUES (?,?,'Documentada',?,?,?,'2026-09-16')
                            ON CONFLICT(profile_id,variable_code) DO NOTHING''',
                         (profile_id, code, note, document['title'] + ' · p. 5', str(path)))
        conn.commit()
        rows = conn.execute('SELECT variable_code,score FROM viability_electoral_scores WHERE profile_id=? ORDER BY variable_code', (profile_id,)).fetchall()
        print('Puntuaciones registradas:', [(r['variable_code'], r['score']) for r in rows])


if __name__ == '__main__':
    main()
