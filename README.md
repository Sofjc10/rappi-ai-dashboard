# Inteligencia de disponibilidad de tiendas

Dashboard interactivo para analizar el comportamiento histórico de la métrica `synthetic_monitoring_visible_stores`.

## Descripción

Aplicación desarrollada en Python para procesar archivos CSV contenidos en un archivo ZIP, consolidar mediciones históricas y presentar indicadores, gráficas y consultas sobre la información.

## Funcionalidades

- Lectura y procesamiento de archivos CSV desde un ZIP.
- Limpieza y consolidación de datos con Pandas.
- Eliminación de marcas de tiempo duplicadas.
- Indicadores de promedio, máximo y mínimo.
- Filtros por rango de fechas.
- Gráficas interactivas con Plotly.
- Consulta de registros históricos.
- Asistente de datos con respuestas calculadas mediante Python.

## Tecnologías utilizadas

- Python
- Streamlit
- Pandas
- Plotly

## Instalación y ejecución

Clonar el repositorio:

```bash
git clone https://github.com/Sofjc10/rappi-ai-dashboard.git
cd rappi-ai-dashboard
```

Crear un entorno virtual:

```bash
python -m venv venv
```

Activar en Windows:

```bash
venv\Scripts\activate
```

Instalar dependencias:

```bash
pip install -r requirements.txt
```

Ejecutar:

```bash
streamlit run app.py
```

## Fuente de datos y metodología

El análisis se realiza sobre la métrica agregada `synthetic_monitoring_visible_stores`.

Los archivos proporcionados contienen valores históricos de tiendas visibles, pero no incluyen identificadores individuales ni estados online/offline por tienda.

## Asistente de datos

El asistente cuenta con un modo local que utiliza Python para calcular respuestas sobre las mediciones procesadas. La integración generativa con Gemini es opcional y requiere una API Key.
