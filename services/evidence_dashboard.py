"""Panel descriptivo de información disponible por perfil."""
from datetime import date, timedelta
from html import escape
from urllib.parse import urlsplit

import altair as alt
import pandas as pd
import streamlit as st

from services.database import connection, table_exists
from services.survey_view import render_survey_consultation
from services.opinion_metrics import eligible_surveys


def weekly_counts(rows, start, end):
    dates = pd.date_range(start, end, freq="D")
    daily = pd.Series(0, index=dates, dtype=int)
    for row in rows:
        stamp = pd.to_datetime(row.get("created_at"), errors="coerce", utc=True)
        if pd.notna(stamp):
            day = stamp.tz_convert("America/Mexico_City").tz_localize(None).normalize()
            if day in daily.index:
                daily.loc[day] += 1
    return daily.resample("W-SUN").sum().rename_axis("Semana").reset_index(name="Registros")


def render_evidence_dashboard(profile_id, profile_name, query):
    st.markdown("""<style>
    .g2-overview {background:linear-gradient(120deg,#031c30,#08435a);border:1px solid #176078;
      border-radius:18px;padding:28px;margin:18px 0;color:#f4fbff;}
    .g2-overview h2 {color:#f4fbff;margin:6px 0;font-size:30px;}
    .g2-overview p {color:#b2d3df;margin:0;}
    .g2-brand {color:#16d6c5;font-weight:700;letter-spacing:2px;font-size:12px;}
    .g2-card {background:linear-gradient(145deg,#082b43,#0c4154);border:1px solid #176078;
      border-radius:14px;padding:22px;min-height:150px;color:#e9f9ff;margin-bottom:18px;}
    .g2-card .label {font-size:14px;color:#b2d3df;}
    .g2-card .value {font-size:36px;font-weight:750;color:#18d5c1;line-height:1.5;}
    .g2-card .note {font-size:12px;color:#b2d3df;}
    </style>""", unsafe_allow_html=True)
    st.markdown(f'<section class="g2-overview"><div class="g2-brand">GO2WIN · INFORMACIÓN DISPONIBLE</div>'
                f'<h2>Mediciones de opinión</h2><p>{escape(profile_name)} · Datos registrados de todo el perfil</p></section>',
                unsafe_allow_html=True)
    studies = query("""SELECT id, name, pollster, territory, fieldwork_date, sample_size,
                              methodology, profile_result_pct, source_url, notes
                       FROM viability_surveys WHERE profile_id=?""", (profile_id,))
    candidates = eligible_surveys(studies)
    careos = [(row, metrics) for row, metrics in candidates if "vote" in metrics]
    selected = None
    if careos:
        index = st.selectbox("Estudio y escenario de intención de voto", range(len(careos)),
            format_func=lambda i: f"{careos[i][0]['fieldwork_date']} · {careos[i][0]['pollster']} · {careos[i][0]['name']}",
            key=f"opinion_study_{profile_id}")
        selected = careos[index]
    for column, (key, label) in zip(st.columns(4), [
        ("vote", "Intención de voto"), ("awareness", "Conocimiento"),
        ("undecided", "Indecisos"), ("rejection", "Rechazo")]):
        match = selected if key in ("vote", "undecided") else next(
            ((row, metrics) for row, metrics in candidates if key in metrics), None)
        value = match[1].get(key) if match else None
        text = f"{value:g}%" if value is not None else "Sin medición"
        note = f"{match[0]['fieldwork_date']} · {match[0]['pollster']}" if value is not None else "Sin dato de encuesta identificable"
        column.markdown(f'<div class="g2-card"><div class="label">{escape(label)}</div>'
                        f'<div class="value">{escape(text)}</div><div class="note">{escape(note)}</div></div>',
                        unsafe_allow_html=True)
        if value is not None:
            column.caption(match[0]['name'])
            try:
                valid_source = urlsplit(match[0]['source_url']).scheme.lower() in ('http', 'https')
            except ValueError:
                valid_source = False
            if valid_source:
                column.link_button("Ver fuente", match[0]['source_url'])
    st.caption("Última medición elegible por fecha de levantamiento; intención e indecisos corresponden al escenario seleccionado. No implica avance semanal. Conocimiento y rechazo pueden proceder de otros estudios, identificados en cada tarjeta.")
    if studies and not candidates:
        st.info("Hay estudios registrados, pero no contienen mediciones elegibles para estas tarjetas. Consulta sus fichas: aprobación, internas y referencias sin ficha completa se conservan por separado.")
    with st.expander("Consultar encuestas y fichas técnicas", expanded=False):
        render_survey_consultation(profile_id, query, "headline_surveys")
    st.markdown("### Información operativa y contexto")
    period = st.selectbox("Periodo de consulta", [4, 8, 12, 26], index=1,
                          format_func=lambda n: f"Últimas {n} semanas", key=f"evidence_period_{profile_id}")
    end = date.today()
    start = end - timedelta(days=period * 7 - 1)
    st.caption(f"Del {start:%d/%m/%Y} al {end:%d/%m/%Y}. Publicaciones por fecha de captura; reportes por fecha de recepción.")
    publications = query("""SELECT p.title, p.url, p.collected_at AS created_at, s.name AS source,
                                  s.source_type, a.topic, a.sentiment
                           FROM publications p JOIN sources s ON s.id=p.source_id
                           LEFT JOIN analyses a ON a.publication_id=p.id
                           WHERE p.profile_id=? ORDER BY p.collected_at DESC""", (profile_id,))
    with connection() as conn:
        reports_available = table_exists(conn, "field_reports")
    reports = query("""SELECT r.id, r.status, r.created_at, t.municipality, t.state
                        FROM field_reports r JOIN territorial_action_plans t ON t.id=r.task_id
                        WHERE t.profile_id=? ORDER BY r.created_at DESC""", (profile_id,)) if reports_available else []
    def in_period(row):
        stamp = pd.to_datetime(row.get("created_at"), errors="coerce", utc=True)
        return pd.notna(stamp) and start <= stamp.tz_convert("America/Mexico_City").date() <= end
    pub_cut = [row for row in publications if in_period(row)]
    report_cut = [row for row in reports if in_period(row)]
    surveys = query("SELECT COUNT(*) AS total FROM viability_surveys WHERE profile_id=?", (profile_id,))
    cards = [
        ("Publicaciones capturadas", len(pub_cut), "Periodo seleccionado · todas las fuentes"),
        ("Reportes recibidos", len(report_cut) if reports_available else "—", "Periodo seleccionado" if reports_available else "Módulo de reportes no disponible"),
        ("Reportes aceptados", sum(row["status"] == "accepted" for row in report_cut) if reports_available else "—", "Estado actual de los reportes del periodo"),
        ("Encuestas y estudios", surveys[0]["total"], "Histórico registrado · revisar ficha técnica"),
    ]
    with st.expander("Resumen operativo del periodo", expanded=False):
        for column, (label, value, note) in zip(st.columns(4), cards):
            column.metric(label, value)
            column.caption(note)
    activity, listening, territory, polling = st.tabs(["Actividad registrada", "Medios y temas", "Información territorial", "Encuestas externas"])
    with activity:
        st.markdown("#### Registros por semana")
        data = pd.concat([weekly_counts(pub_cut, start, end).assign(Fuente="Publicaciones"),
                          weekly_counts(report_cut, start, end).assign(Fuente="Reportes")], ignore_index=True)
        chart = alt.Chart(data).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
            x=alt.X("Semana:T", title="Semana de registro"), y=alt.Y("Registros:Q", title="Registros", axis=alt.Axis(tickMinStep=1)),
            color=alt.Color("Fuente:N", scale=alt.Scale(range=["#12cbb8", "#70ccef"])),
            tooltip=[alt.Tooltip("Semana:T", format="%d/%m/%Y"), "Fuente:N", "Registros:Q"]).properties(height=280)
        st.altair_chart(chart, use_container_width=True)
        st.caption("Conteos de información recibida. No miden intención de voto ni impacto electoral. Las semanas extremas pueden ser parciales.")
        if report_cut:
            summary = pd.Series([r["status"] for r in report_cut]).value_counts().rename_axis("Estado").reset_index(name="Reportes")
            summary["Estado"] = summary["Estado"].replace({"pending": "Por validar", "accepted": "Aceptado", "correction": "Corrección solicitada"})
            st.dataframe(summary, hide_index=True, use_container_width=True)
        else:
            st.info("Sin reportes de campo registrados en este periodo.")
    with listening:
        st.caption("Incluye las fuentes registradas; consulta su tipo para distinguir medios, redes y otros canales. Los temas provienen del análisis almacenado.")
        topics = pd.Series([r["topic"] for r in pub_cut if r.get("topic")], dtype=str).value_counts().head(10)
        if len(topics):
            st.bar_chart(topics.rename("Publicaciones"), color="#12cbb8")
        else:
            st.info("Sin temas analizados en el periodo.")
        if pub_cut:
            frame = pd.DataFrame(pub_cut).rename(columns={"title": "Título", "source": "Fuente", "source_type": "Tipo", "topic": "Tema", "sentiment": "Tono", "created_at": "Captura", "url": "Enlace"})
            st.dataframe(frame, hide_index=True, use_container_width=True,
                         column_config={"Enlace": st.column_config.LinkColumn("Enlace", display_text="Abrir")})
        else:
            st.info("Sin publicaciones capturadas en el periodo.")
        st.caption("La conversación registrada no representa al electorado ni sustituye una encuesta.")
    with territory:
        st.markdown("#### Distribución de reportes recibidos")
        if report_cut:
            frame = pd.DataFrame(report_cut).fillna("")
            frame["municipality"] = frame["municipality"].replace("", "Sin municipio registrado")
            distribution = frame.groupby(["state", "municipality"]).size().reset_index(name="Reportes")
            distribution = distribution.rename(columns={"state": "Estado", "municipality": "Municipio"})
            st.dataframe(distribution, hide_index=True, use_container_width=True)
        else:
            st.info("Sin reportes territoriales en el periodo. No se calcula cobertura porcentual sin un universo definido.")
        st.caption("Distribución de información disponible; no identifica territorios prioritarios ni estima apoyo electoral.")
    with polling:
        render_survey_consultation(profile_id, query, "overview_surveys")
