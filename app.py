import streamlit as st
import pandas as pd
import plotly.express as px
import zipfile
import io
import re
import os
import requests

st.set_page_config(page_title="Rappi | Store Availability AI", page_icon="📊", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 1.5rem; padding-bottom: 2rem;}
[data-testid="stMetric"] {background: #f5f7fb; padding: 14px; border-radius: 12px; border: 1px solid #e7eaf0;}
h1, h2, h3 {letter-spacing: -0.4px;}
</style>
""", unsafe_allow_html=True)

st.title("📊 Store Availability Intelligence")
st.caption("Análisis histórico de la métrica synthetic_monitoring_visible_stores")


@st.cache_data(show_spinner=False)
def load_zip(file_bytes):
    records = []

    with zipfile.ZipFile(io.BytesIO(file_bytes)) as archive:
        csv_names = [
            n for n in archive.namelist()
            if n.lower().endswith(".csv")
            and not n.startswith("__MACOSX/")
        ]

        for name in csv_names:
            try:
                raw = pd.read_csv(
                    archive.open(name),
                    encoding="latin1"
                )

                if raw.empty or len(raw.columns) < 5:
                    continue

                metric_col = "metric (sf_metric)"

                if metric_col not in raw.columns:
                    continue

                raw = raw[
                    raw[metric_col].astype(str).str.contains(
                        "synthetic_monitoring_visible_stores",
                        case=False,
                        na=False
                    )
                ]

                if raw.empty:
                    continue

                row = raw.iloc[0]

                for col in raw.columns[4:]:
                    clean_col = str(col).split(" (", 1)[0]

                    timestamp = pd.to_datetime(
                        clean_col,
                        format="%a %b %d %Y %H:%M:%S GMT%z",
                        errors="coerce"
                    )

                    value = pd.to_numeric(
                        row[col],
                        errors="coerce"
                    )

                    if pd.notna(timestamp) and pd.notna(value):
                        records.append(
                            (timestamp, float(value), name)
                        )

            except Exception:
                continue

    if not records:
        return (
            pd.DataFrame(
                columns=["fecha", "tiendas_visibles", "archivo"]
            ),
            len(csv_names),
            0
        )

    df = pd.DataFrame(
        records,
        columns=["fecha", "tiendas_visibles", "archivo"]
    )

    df = (
        df.sort_values("fecha")
        .drop_duplicates(subset=["fecha"], keep="last")
        .reset_index(drop=True)
    )

    return df, len(csv_names), len(csv_names)


def fmt_num(n):
    return f"{n:,.0f}".replace(",", ".")

def build_answer(question, data):
    q = question.lower()
    total = len(data)
    avg = data["tiendas_visibles"].mean()
    maximum = data.loc[data["tiendas_visibles"].idxmax()]
    minimum = data.loc[data["tiendas_visibles"].idxmin()]
    first, last = data.iloc[0], data.iloc[-1]
    change = last["tiendas_visibles"] - first["tiendas_visibles"]
    change_pct = (change / first["tiendas_visibles"] * 100) if first["tiendas_visibles"] else 0

    if any(w in q for w in ["máximo", "maximo", "mayor", "más alto", "mas alto", "pico"]):
        return f"El valor máximo registrado fue **{fmt_num(maximum['tiendas_visibles'])}**, el {maximum['fecha']:%d/%m/%Y a las %H:%M:%S}."
    if any(w in q for w in ["mínimo", "minimo", "menor", "más bajo", "mas bajo"]):
        return f"El valor mínimo registrado fue **{fmt_num(minimum['tiendas_visibles'])}**, el {minimum['fecha']:%d/%m/%Y a las %H:%M:%S}."
    if any(w in q for w in ["promedio", "media", "promedio"]):
        return f"El promedio de la métrica durante el periodo analizado fue **{fmt_num(avg)}**."
    if any(w in q for w in ["cambio", "variación", "variacion", "creció", "crecio", "disminuyó", "disminuyo", "tendencia"]):
        direction = "aumentó" if change > 0 else "disminuyó" if change < 0 else "se mantuvo"
        return (f"Entre el primer y el último registro, la métrica {direction} "
                f"**{fmt_num(abs(change))}** ({change_pct:+.2f}%). "
                f"Pasó de {fmt_num(first['tiendas_visibles'])} a {fmt_num(last['tiendas_visibles'])}.")
    if any(w in q for w in ["cuántos", "cuantos", "registros", "datos", "mediciones"]):
        return f"El conjunto contiene **{fmt_num(total)} mediciones únicas**, desde {first['fecha']:%d/%m/%Y %H:%M} hasta {last['fecha']:%d/%m/%Y %H:%M}."
    return (f"Resumen: hay **{fmt_num(total)} mediciones**. El promedio es **{fmt_num(avg)}**, "
            f"el máximo es **{fmt_num(maximum['tiendas_visibles'])}** y el mínimo es "
            f"**{fmt_num(minimum['tiendas_visibles'])}**. Puedes preguntarme por máximo, mínimo, "
            f"promedio, cantidad de registros o tendencia.")

def ask_gemini(question, data, api_key):
    summary = {
        "mediciones": int(len(data)),
        "fecha_inicio": str(data.fecha.min()),
        "fecha_fin": str(data.fecha.max()),
        "promedio": round(float(data.tiendas_visibles.mean()), 2),
        "minimo": round(float(data.tiendas_visibles.min()), 2),
        "maximo": round(float(data.tiendas_visibles.max()), 2),
        "primer_valor": round(float(data.iloc[0].tiendas_visibles), 2),
        "ultimo_valor": round(float(data.iloc[-1].tiendas_visibles), 2),
    }
    prompt = (
        "Eres un asistente analítico para un dashboard de disponibilidad de tiendas. "
        "Responde en español, de forma clara y breve, usando exclusivamente este resumen. "
        "No inventes datos ni afirmes que existen tiendas individuales, estados online/offline "
        "o identificadores de tienda: el dataset solo contiene una serie temporal agregada "
        "llamada synthetic_monitoring_visible_stores. Si no alcanza la información, dilo. "
        f"Resumen verificado: {summary}. Pregunta: {question}"
    )
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    response = requests.post(url, params={"key": api_key},
        json={"contents": [{"parts": [{"text": prompt}]}]},
        timeout=20)
    response.raise_for_status()
    result = response.json()
    return result["candidates"][0]["content"]["parts"][0]["text"]

with st.sidebar:
    st.header("⚙️ Datos y configuración")
    uploaded = st.file_uploader("Carga el archivo ZIP con los CSV", type=["zip"])
    st.caption("El ZIP se procesa en memoria; no se modifica el archivo original.")
    gemini_key = st.text_input("Gemini API Key (opcional)", type="password",
                               help="Si no agregas una clave, el asistente responde con análisis local basado en reglas.")
    st.divider()
    st.caption("Fuente: archivos CSV entregados para la prueba técnica.")

if not uploaded:
    st.info("👈 Carga **Archivo.zip** en el panel izquierdo para comenzar.")
    st.markdown("La aplicación consolidará los CSV, eliminará marcas de tiempo duplicadas y calculará métricas sobre la serie histórica.")
    st.stop()

with st.spinner("Leyendo y consolidando los archivos CSV..."):
    df, csv_count, files_read = load_zip(uploaded.getvalue())

if df.empty:
    st.error("No se encontraron mediciones válidas. Verifica que hayas cargado el ZIP original.")
    st.stop()

st.success(f"Datos procesados: {files_read} archivos útiles de {csv_count} CSV encontrados · {len(df):,} marcas de tiempo únicas.")
min_date, max_date = df.fecha.min().date(), df.fecha.max().date()

st.markdown("""
<style>
[data-testid="stMetric"] {
    background-color: #f1f5f9;
    padding: 18px;
    border-radius: 12px;
    border: 1px solid #cbd5e1;
}

[data-testid="stMetricLabel"] {
    color: #334155 !important;
}

[data-testid="stMetricLabel"] p {
    color: #334155 !important;
    font-weight: 600 !important;
}

[data-testid="stMetricValue"] {
    color: #0f172a !important;
    font-weight: 700 !important;
}
</style>
""", unsafe_allow_html=True)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Promedio de tiendas visibles", fmt_num(df.tiendas_visibles.mean()))
c2.metric("Máximo registrado", fmt_num(df.tiendas_visibles.max()))
c3.metric("Mínimo registrado", fmt_num(df.tiendas_visibles.min()))
c4.metric("Mediciones únicas", fmt_num(len(df)))

st.subheader("Evolución histórica")
d1, d2 = st.columns(2)
with d1:
    start_date = st.date_input("Desde", value=min_date, min_value=min_date, max_value=max_date)
with d2:
    end_date = st.date_input("Hasta", value=max_date, min_value=min_date, max_value=max_date)

filtered = df[(df.fecha.dt.date >= start_date) & (df.fecha.dt.date <= end_date)]
if filtered.empty:
    st.warning("No hay mediciones en el rango seleccionado.")
    st.stop()

fig = px.line(filtered, x="fecha", y="tiendas_visibles",
              labels={"fecha": "Fecha y hora", "tiendas_visibles": "Tiendas visibles"},
              title="Cantidad de tiendas visibles a través del tiempo")
fig.update_layout(hovermode="x unified", margin=dict(l=10, r=10, t=55, b=10))
fig.update_traces(line=dict(width=2))
st.plotly_chart(fig, use_container_width=True)

left, right = st.columns(2)
with left:
    st.subheader("Distribución de valores")
    hist = px.histogram(filtered, x="tiendas_visibles", nbins=30,
                        labels={"tiendas_visibles": "Tiendas visibles"})
    st.plotly_chart(hist, use_container_width=True)
with right:
    st.subheader("Resumen estadístico")
    stats = filtered["tiendas_visibles"].describe().rename({
        "count": "Mediciones", "mean": "Promedio", "std": "Desviación estándar",
        "min": "Mínimo", "25%": "Percentil 25", "50%": "Mediana",
        "75%": "Percentil 75", "max": "Máximo"})
    st.dataframe(stats.to_frame("Valor").style.format("{:,.2f}"), use_container_width=True)

with st.expander("Ver registros históricos"):
    st.dataframe(filtered[["fecha", "tiendas_visibles"]].sort_values("fecha", ascending=False),
                 use_container_width=True, hide_index=True)
    st.download_button("Descargar datos consolidados (CSV)",
        data=filtered[["fecha", "tiendas_visibles"]].to_csv(index=False).encode("utf-8"),
        file_name="tiendas_visibles_consolidadas.csv", mime="text/csv")

st.divider()
st.header("🤖 AI Data Assistant")
st.caption("Pregunta sobre la serie histórica. Las respuestas se basan en las mediciones procesadas.")
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
for msg in st.session_state.chat_history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

question = st.chat_input("Ej. ¿Cuál fue el valor máximo registrado?")
if question:
    st.session_state.chat_history.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        try:
            if gemini_key:
                answer = ask_gemini(question, filtered, gemini_key)
                st.markdown(answer)
                st.caption("Respuesta redactada por Gemini a partir de métricas calculadas localmente.")
            else:
                answer = build_answer(question, filtered)
                st.markdown(answer)
                st.caption("Modo local: respuesta calculada con Python. Agrega una Gemini API Key para interpretación generativa.")
        except Exception as e:
            answer = build_answer(question, filtered)
            st.markdown(answer)
            st.caption("Gemini no respondió; se utilizó el análisis local como respaldo.")
    st.session_state.chat_history.append({"role": "assistant", "content": answer})

st.caption("Nota metodológica: el CSV contiene una métrica agregada de tiendas visibles en el tiempo; no contiene identificadores ni estados individuales online/offline.")
