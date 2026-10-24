"""Consulta descriptiva de estudios registrados, sin consolidar mediciones."""

from urllib.parse import urlsplit

import pandas as pd
import streamlit as st


def render_survey_consultation(profile_id, query, key_prefix):
    rows = query(
        """SELECT id, name, pollster, territory, fieldwork_date, sample_size,
                  methodology, profile_result_pct, source_url, notes
           FROM viability_surveys WHERE profile_id = ?
           ORDER BY fieldwork_date DESC, id DESC""",
        (profile_id,),
    )
    st.markdown("#### Consulta de encuestas y estudios registrados")
    st.caption(
        "Resultados originales por perfil. El registro puede incluir encuestas externas "
        "y ejercicios de campo; consulta la metodología para identificar su origen. "
        "No se promedian internas partidistas, aprobación e intención de voto."
    )
    if not rows:
        st.info("Sin estudios registrados para este perfil. No hay medición disponible.")
        return
    frame = pd.DataFrame([dict(row) for row in rows]).fillna("")
    filters = st.columns(3)
    mask = pd.Series(True, index=frame.index)
    for column, field, label in zip(filters, ("pollster", "territory", "name"),
                                    ("Encuestadora", "Territorio", "Estudio o pregunta registrada")):
        options = sorted({str(value) for value in frame[field] if str(value).strip()})
        selected = column.multiselect(label, options, key=f"{key_prefix}_{field}_{profile_id}")
        if selected:
            mask &= frame[field].isin(selected)
    visible = frame.loc[mask].copy()
    st.caption(f"{len(visible)} de {len(frame)} registros. Ordenados por fecha de levantamiento registrada.")
    if visible.empty:
        st.info("No hay estudios que coincidan con los filtros.")
        return
    # Only expose web links as clickable sources; retain the original in the ficha.
    visible["source_link"] = visible["source_url"].map(
        lambda value: value if urlsplit(str(value)).scheme.lower() in ("http", "https") else None
    )
    display = visible[["name", "pollster", "territory", "fieldwork_date", "sample_size",
                       "profile_result_pct", "source_link"]].rename(columns={
        "name": "Estudio", "pollster": "Encuestadora", "territory": "Territorio",
        "fieldwork_date": "Levantamiento", "sample_size": "Muestra",
        "profile_result_pct": "Resultado del perfil (%)", "source_link": "Fuente",
    })
    st.dataframe(display, use_container_width=True, hide_index=True,
                 column_config={"Fuente": st.column_config.LinkColumn("Fuente", display_text="Abrir fuente")})
    st.caption("El porcentaje corresponde al estudio y pregunta indicados; no constituye una tendencia semanal ni una validación metodológica.")
    for record in visible.to_dict("records"):
        with st.expander(f"Ficha técnica · {record['name']} · {record['pollster'] or 'Sin encuestadora'} · {record['fieldwork_date'] or 'Sin fecha'} · #{record['id']}"):
            st.write("**Metodología:**", record["methodology"] or "No registrada")
            st.write("**Observaciones y otros resultados:**", record["notes"] or "No registrados")
            st.write("**Fuente registrada:**", record["source_url"] or "No registrada")
            missing = [label for field, label in (("pollster", "encuestadora"),
                       ("fieldwork_date", "fecha"), ("sample_size", "muestra"),
                       ("methodology", "metodología"), ("source_url", "fuente")) if not record[field]]
            if missing:
                st.warning("Ficha incompleta: falta " + ", ".join(missing) + ".")
