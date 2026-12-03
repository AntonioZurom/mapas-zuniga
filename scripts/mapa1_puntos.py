"""Mapa interactivo de los compromisos asumidos en espacios de diálogo.

Lee el CSV de compromisos de datos/, pone un punto por compromiso sobre
OpenStreetMap y guarda el mapa en mapas/mapa1_puntos.html.

Uso (desde la carpeta mapas-zuniga, con el entorno activado):
    python scripts/mapa1_puntos.py
"""
import html
from pathlib import Path

import folium
import pandas as pd
from folium.plugins import MarkerCluster

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "datos" / "Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv"
SALIDA = RAIZ / "mapas" / "mapa1_puntos.html"

# Límites aproximados del Perú, para detectar coordenadas fuera del país
LAT_MIN, LAT_MAX = -18.5, 0.1
LON_MIN, LON_MAX = -81.5, -68.5

# ---- 1. Leer el CSV -----------------------------------------------------------
# El archivo viene en latin-1 (no en UTF-8) y separado por punto y coma.
df = pd.read_csv(CSV, encoding="latin-1", sep=";")
filas_csv = len(df)
print(f"Filas en el CSV: {filas_csv}")

# ---- 2. Limpiar las coordenadas ----------------------------------------------
# Algunas latitudes traen un carácter extraño delante (por ejemplo "?-14.8818").
df["lat"] = pd.to_numeric(
    df["LATITUD"].astype(str).str.strip().str.replace(r"[^0-9.\-]", "", regex=True),
    errors="coerce",
)
df["lon"] = pd.to_numeric(df["LONGITUD"], errors="coerce")

# Todo el Perú está al sur del ecuador: una latitud positiva con una longitud
# válida del Perú es un error de signo (le falta el "-").
signo = (df["lat"] > 0) & df["lon"].between(LON_MIN, LON_MAX)
df.loc[signo, "lat"] = -df.loc[signo, "lat"]

validos = (
    df["lat"].between(LAT_MIN, LAT_MAX) & df["lon"].between(LON_MIN, LON_MAX)
)
puntos = df[validos].copy()
descartados = df[~validos]

print(f"Latitudes con caracteres extraños corregidas: {df['LATITUD'].astype(str).str.startswith('?').sum()}")
print(f"Latitudes con signo corregido (positivas -> negativas): {signo.sum()}")
print(f"Filas sin coordenadas válidas (no se dibujan): {len(descartados)}")

# ---- 3. Crear el mapa ---------------------------------------------------------
mapa = folium.Map(location=[-9.2, -75.0], zoom_start=5, tiles="OpenStreetMap")

# Muchos compromisos comparten las mismas coordenadas (el centro del distrito).
# El agrupador los junta y, al acercarse, los separa para poder abrir cada uno.
grupo = MarkerCluster(
    name="Compromisos",
    options={"spiderfyOnMaxZoom": True, "showCoverageOnHover": False},
).add_to(mapa)

COLORES = {"PIP": "blue", "ACTIVIDAD": "orange"}

for _, fila in puntos.iterrows():
    caso = html.escape(str(fila["NOMBRE DEL CASO"]))
    region = html.escape(str(fila["REGIÓN"]))
    tipo = html.escape(str(fila["TIPO DE COMPROMISO"]))
    popup_html = (
        f"<b>Caso:</b> {caso}<br>"
        f"<b>Región:</b> {region}<br>"
        f"<b>Tipo de compromiso:</b> {tipo}"
    )
    folium.Marker(
        location=[fila["lat"], fila["lon"]],
        popup=folium.Popup(popup_html, max_width=350),
        tooltip=f"{fila['REGIÓN']} · {fila['TIPO DE COMPROMISO']}",
        icon=folium.Icon(color=COLORES.get(fila["TIPO DE COMPROMISO"], "gray"), icon="circle", prefix="fa"),
    ).add_to(grupo)

# Leyenda sencilla
leyenda = """
<div style="position: fixed; bottom: 30px; left: 30px; z-index: 9999; background: white;
            padding: 8px 12px; border: 1px solid #999; border-radius: 6px; font-size: 13px;">
  <b>Tipo de compromiso</b><br>
  <span style="color:#38aadd;">&#9679;</span> PIP (proyecto de inversión pública)<br>
  <span style="color:#f69730;">&#9679;</span> Actividad
</div>
"""
mapa.get_root().html.add_child(folium.Element(leyenda))

SALIDA.parent.mkdir(exist_ok=True)
mapa.save(SALIDA)
print(f"Puntos en el mapa: {len(puntos)}")
print(f"Ubicaciones distintas: {puntos.groupby(['lat', 'lon']).ngroups}")
print(f"Mapa guardado en: {SALIDA}")
