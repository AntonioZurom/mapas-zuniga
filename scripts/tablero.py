"""Tablero de mapas en un solo archivo: index.html en la raíz del repositorio.

Contiene un título, cuatro cifras clave y cuatro mapas de folium (todos con
zoom y OpenStreetMap de fondo), uno debajo del otro:
  1) Puntos de compromisos.
  2) Mapa de calor de esos mismos puntos.
  3) Coropleta de compromisos por departamento (dato al pasar el cursor).
  4) Cusco: grilla de población 2020 y cambio por distrito, como capas.

Uso (desde la carpeta mapas-zuniga, con el entorno activado):
    python scripts/tablero.py
Requiere haber ejecutado antes scripts/mapa3_raster.py (usa mapas/indicadores.csv
y el raster recortado del Cusco).
"""
import base64
import html
import io
import unicodedata
from pathlib import Path

import folium
import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd
import rasterio
from folium.plugins import HeatMap, MarkerCluster
from rasterio.warp import Resampling, calculate_default_transform, reproject

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
DATOS, MAPAS = RAIZ / "datos", RAIZ / "mapas"
CSV = DATOS / "Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv"
DEPARTAMENTO = "Cusco"
OSM = "OpenStreetMap"
ALTO_MAPA = 560  # píxeles


def clave(nombre):
    s = unicodedata.normalize("NFKD", str(nombre)).encode("ascii", "ignore").decode()
    return s.replace(" ", "").upper().strip()


def miles(n):
    return f"{n:,.0f}".replace(",", " ")


# =============================================================================
# Datos
# =============================================================================
comp = pd.read_csv(CSV, encoding="latin-1", sep=";")

# Coordenadas: mismas correcciones que en mapa1_puntos.py
comp["lat"] = pd.to_numeric(comp["LATITUD"].astype(str).str.strip()
                            .str.replace(r"[^0-9.\-]", "", regex=True), errors="coerce")
comp["lon"] = pd.to_numeric(comp["LONGITUD"], errors="coerce")
signo = (comp["lat"] > 0) & comp["lon"].between(-81.5, -68.5)
comp.loc[signo, "lat"] = -comp.loc[signo, "lat"]
puntos = comp[comp["lat"].between(-18.5, 0.1) & comp["lon"].between(-81.5, -68.5)]

# Departamentos (GADM 1) con el conteo de compromisos
deptos = gpd.read_file(DATOS / "gadm41_PER_1.json")
deptos["clave"] = deptos["NAME_1"].map(clave)
conteo = comp.groupby("REGIÓN").size().rename("compromisos").reset_index()
conteo["clave"] = conteo["REGIÓN"].map(clave)
deptos = deptos.merge(conteo[["clave", "compromisos"]], on="clave", how="left")
deptos["compromisos"] = deptos["compromisos"].fillna(0).astype(int)
NOMBRES = {"LaLibertad": "La Libertad", "MadredeDios": "Madre de Dios",
           "SanMartín": "San Martín", "LimaProvince": "Lima Metropolitana"}
deptos["departamento"] = deptos["NAME_1"].replace(NOMBRES)
deptos["geometry"] = deptos.geometry.simplify(0.005, preserve_topology=True)

# Distritos del Cusco con los indicadores calculados en mapa3_raster.py
ind = pd.read_csv(MAPAS / "indicadores.csv")
distritos = gpd.read_file(DATOS / "gadm41_PER_3.json")
distritos = distritos[distritos["NAME_1"] == DEPARTAMENTO][["GID_3", "geometry"]]
distritos = distritos.merge(ind, on="GID_3", how="left")
distritos["geometry"] = distritos.geometry.simplify(0.002, preserve_topology=True)

# =============================================================================
# Cifras clave
# =============================================================================
pob00, pob20 = ind["pob_2000"].sum(), ind["pob_2020"].sum()
cifras = [
    (miles(len(comp)), "compromisos registrados"),
    (f"{comp['NOMBRE DEL CASO'].nunique()}", "espacios de diálogo (casos)"),
    (f"{(deptos['compromisos'] > 0).sum()} de {len(deptos)}", "departamentos con compromisos"),
    (f"{(pob20 - pob00) / pob00 * 100:+.1f} %".replace(".", ","),
     f"cambio de población del {DEPARTAMENTO}, 2000-2020"),
]


# =============================================================================
# Mapa 1: puntos
# =============================================================================
def mapa_puntos():
    m = folium.Map(location=[-9.2, -75], zoom_start=5, tiles=OSM)
    grupo = MarkerCluster(options={"spiderfyOnMaxZoom": True,
                                   "showCoverageOnHover": False}).add_to(m)
    colores = {"PIP": "blue", "ACTIVIDAD": "orange"}
    for _, f in puntos.iterrows():
        texto = (f"<b>Caso:</b> {html.escape(str(f['NOMBRE DEL CASO']))}<br>"
                 f"<b>Región:</b> {html.escape(str(f['REGIÓN']))}<br>"
                 f"<b>Tipo de compromiso:</b> {html.escape(str(f['TIPO DE COMPROMISO']))}")
        folium.Marker([f["lat"], f["lon"]], popup=folium.Popup(texto, max_width=350),
                      tooltip=f"{f['REGIÓN']} · {f['TIPO DE COMPROMISO']}",
                      icon=folium.Icon(color=colores.get(f["TIPO DE COMPROMISO"], "gray"),
                                       icon="circle", prefix="fa")).add_to(grupo)
    return m


# =============================================================================
# Mapa 2: mapa de calor
# =============================================================================
def mapa_calor():
    m = folium.Map(location=[-9.2, -75], zoom_start=5, tiles=OSM)
    HeatMap(puntos[["lat", "lon"]].values.tolist(), radius=18, blur=22,
            min_opacity=0.35).add_to(m)
    return m


# =============================================================================
# Mapa 3: coropleta por departamento
# =============================================================================
CLASES_DEP = [(0, 0, "#d9d9d9"), (1, 10, "#cce3fd"), (11, 20, "#84b9f3"),
              (21, 50, "#338ced"), (51, 100, "#1b64be"), (101, 10_000, "#0e3d7e")]


def color_dep(n):
    return next(c for lo, hi, c in CLASES_DEP if lo <= n <= hi)


def mapa_coropleta():
    m = folium.Map(location=[-9.2, -75], zoom_start=5, tiles=OSM)
    folium.GeoJson(
        deptos[["departamento", "compromisos", "geometry"]],
        style_function=lambda f: {"fillColor": color_dep(f["properties"]["compromisos"]),
                                  "color": "white", "weight": 1, "fillOpacity": 0.8},
        highlight_function=lambda f: {"weight": 3, "color": "#333333"},
        tooltip=folium.GeoJsonTooltip(fields=["departamento", "compromisos"],
                                      aliases=["Departamento:", "Compromisos:"]),
    ).add_to(m)
    leyenda(m, "Compromisos", [("Sin compromisos", "#d9d9d9"), ("1 a 10", "#cce3fd"),
                               ("11 a 20", "#84b9f3"), ("21 a 50", "#338ced"),
                               ("51 a 100", "#1b64be"), ("Más de 100", "#0e3d7e")])
    return m


# =============================================================================
# Mapa 4: Cusco, grilla de población y cambio por distrito
# =============================================================================
def grilla_png(ruta):
    """Reproyecta el raster a Web Mercator (la proyección del mapa base) y lo
    convierte en una imagen PNG con colores; devuelve la imagen y sus límites."""
    with rasterio.open(ruta) as src:
        transf, ancho, alto = calculate_default_transform(src.crs, "EPSG:3857", src.width,
                                                          src.height, *src.bounds)
        destino = np.full((alto, ancho), np.nan, dtype="float32")
        reproject(rasterio.band(src, 1), destino, src_transform=src.transform, src_crs=src.crs,
                  dst_transform=transf, dst_crs="EPSG:3857", src_nodata=src.nodata,
                  dst_nodata=np.nan, resampling=Resampling.nearest)
        izq, sup = transf * (0, 0)
        der, inf = transf * (ancho, alto)
    # Límites de la imagen en grados (Leaflet los pide en lat/lon)
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)
    lon_o, lat_s = t.transform(izq, inf)
    lon_e, lat_n = t.transform(der, sup)

    valores = np.where(destino > 0, destino, np.nan)
    escala = np.log10(np.clip(valores, 1, None))  # escala logarítmica: 1 a 10 000 hab/celda
    norm = np.clip(escala / 4, 0, 1)
    rgba = plt.get_cmap("YlOrRd")(norm)
    rgba[..., 3] = np.where(np.isnan(valores), 0, 0.85)  # transparente donde no hay datos
    buf = io.BytesIO()
    plt.imsave(buf, rgba, format="png")
    uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    return uri, [[lat_s, lon_o], [lat_n, lon_e]]


CLASES_CAMBIO = [(-np.inf, -20, "#c4314b"), (-20, -5, "#f1a1ad"), (-5, 5, "#efefef"),
                 (5, 20, "#9dc8f7"), (20, 50, "#338ced"), (50, np.inf, "#0f4a96")]


def color_cambio(v):
    if v is None or pd.isna(v):
        return "#bdbdbd"
    return next(c for lo, hi, c in CLASES_CAMBIO if lo <= v < hi)


def mapa_region():
    centro = distritos.dissolve().geometry.iloc[0].centroid
    m = folium.Map(location=[centro.y, centro.x], zoom_start=7, tiles=OSM)

    uri, limites = grilla_png(DATOS / f"per_ppp_2020_1km_{DEPARTAMENTO.lower()}.tif")
    folium.raster_layers.ImageOverlay(uri, bounds=limites, name="Grilla de población 2020 (1 km)",
                                      opacity=0.85, interactive=False, zindex=1).add_to(m)

    capa = distritos[["provincia", "distrito", "pob_2000", "pob_2020", "cambio_pct",
                      "densidad_2020", "geometry"]].copy()
    for col in ["pob_2000", "pob_2020"]:
        capa[col + "_txt"] = capa[col].map(miles)
    capa["cambio_txt"] = capa["cambio_pct"].map(lambda v: f"{v:+.1f} %".replace(".", ","))
    capa["densidad_txt"] = capa["densidad_2020"].map(lambda v: f"{v:,.1f} hab/km²".replace(",", " ").replace(".", ","))
    folium.GeoJson(
        capa.drop(columns=["pob_2000", "pob_2020"]),
        name="Cambio de población por distrito, 2000-2020",
        style_function=lambda f: {"fillColor": color_cambio(f["properties"]["cambio_pct"]),
                                  "color": "#666666", "weight": 0.5, "fillOpacity": 0.75},
        highlight_function=lambda f: {"weight": 2.5, "color": "#222222"},
        tooltip=folium.GeoJsonTooltip(
            fields=["distrito", "provincia", "pob_2000_txt", "pob_2020_txt", "cambio_txt", "densidad_txt"],
            aliases=["Distrito:", "Provincia:", "Población 2000:", "Población 2020:",
                     "Cambio:", "Densidad 2020:"]),
    ).add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    leyenda(m, "Cambio 2000-2020", [("Pérdida > 20 %", "#c4314b"), ("Pérdida 5-20 %", "#f1a1ad"),
                                    ("Estable (±5 %)", "#efefef"), ("Crec. 5-20 %", "#9dc8f7"),
                                    ("Crec. 20-50 %", "#338ced"), ("Crec. > 50 %", "#0f4a96")],
            extra="<div style='margin-top:6px'><b>Grilla 2020</b><br>"
                  "<span style='display:inline-block;width:110px;height:10px;"
                  "background:linear-gradient(90deg,#ffffcc,#fd8d3c,#800026)'></span><br>"
                  "<span style='font-size:11px'>1 → 10 000 hab. por km²</span></div>")
    return m


# =============================================================================
# Utilidades de presentación
# =============================================================================
def leyenda(m, titulo, items, extra=""):
    filas = "".join(f"<div><span style='display:inline-block;width:12px;height:12px;"
                    f"background:{c};border:1px solid #999;margin-right:6px'></span>{t}</div>"
                    for t, c in items)
    m.get_root().html.add_child(folium.Element(
        f"<div style='position:fixed;bottom:24px;left:12px;z-index:9999;background:white;"
        f"padding:8px 10px;border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.3);"
        f"font:12px/1.5 sans-serif'><b>{titulo}</b>{filas}{extra}</div>"))


def incrustar(m):
    """Devuelve el mapa como un iframe autocontenido (sin archivos aparte)."""
    contenido = m.get_root().render()
    return (f'<iframe srcdoc="{html.escape(contenido, quote=True)}" '
            f'style="width:100%;height:{ALTO_MAPA}px;border:0;border-radius:8px" '
            f'loading="lazy"></iframe>')


secciones = [
    ("1. Compromisos en el territorio",
     f"Un punto por compromiso ({len(puntos)}). Los puntos que comparten ubicación se agrupan; "
     "acérquese o haga clic en un grupo para separarlos. Azul: PIP; naranja: actividad.",
     mapa_puntos()),
    ("2. ¿Dónde se concentran?",
     "Mapa de calor de los mismos puntos: los tonos más intensos indican más compromisos cercanos.",
     mapa_calor()),
    ("3. Compromisos por departamento",
     "Pase el cursor sobre un departamento para ver su número de compromisos.",
     mapa_coropleta()),
    (f"4. {DEPARTAMENTO}: población y cambio por distrito",
     "Use el control de capas (arriba a la derecha) para prender o apagar la grilla de población "
     "2020 y el cambio por distrito. Pase el cursor sobre un distrito para ver sus datos.",
     mapa_region()),
]

tarjetas = "".join(f"<div class='cifra'><div class='valor'>{v}</div><div class='etq'>{e}</div></div>"
                   for v, e in cifras)
cuerpo = "".join(f"<section><h2>{t}</h2><p>{d}</p>{incrustar(m)}</section>"
                 for t, d, m in secciones)

pagina = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Compromisos en espacios de diálogo · Tablero de mapas</title>
<style>
  body {{ margin:0; font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
         color:#1a1a1a; background:#f5f6f8; }}
  main {{ max-width:1100px; margin:0 auto; padding:28px 20px 40px; }}
  h1 {{ font-size:26px; margin:0 0 4px; }}
  .sub {{ color:#555; margin:0 0 22px; }}
  .cifras {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin-bottom:28px; }}
  .cifra {{ background:white; border-radius:10px; padding:16px; box-shadow:0 1px 3px rgba(0,0,0,.08); }}
  .valor {{ font-size:28px; font-weight:700; color:#0e3d7e; }}
  .etq {{ font-size:13px; color:#555; margin-top:2px; }}
  section {{ background:white; border-radius:10px; padding:18px; margin-bottom:22px;
             box-shadow:0 1px 3px rgba(0,0,0,.08); }}
  h2 {{ font-size:18px; margin:0 0 4px; }}
  section p {{ color:#555; font-size:14px; margin:0 0 12px; }}
  footer {{ font-size:12.5px; color:#555; line-height:1.6; }}
  footer a {{ color:#1b64be; }}
  @media (max-width:760px) {{ .cifras {{ grid-template-columns:repeat(2,1fr); }} }}
</style>
</head>
<body>
<main>
  <h1>Compromisos asumidos en espacios de diálogo en el Perú</h1>
  <p class="sub">Tablero de mapas · datos a junio de 2026</p>
  <div class="cifras">{tarjetas}</div>
  {cuerpo}
  <footer>
    <b>Fuentes</b><br>
    Compromisos: Plataforma Nacional de Datos Abiertos, «Compromisos abiertos en espacios de diálogo» (junio de 2026),
    <a href="https://www.datosabiertos.gob.pe" target="_blank">datosabiertos.gob.pe</a>.
    Se corrigieron 29 latitudes con un carácter extraño y 13 latitudes de Loreto con el signo invertido.<br>
    Límites departamentales y distritales: GADM 4.1, <a href="https://gadm.org" target="_blank">gadm.org</a>.<br>
    Población: WorldPop, estimaciones por celda de 1 km para 2000 y 2020,
    <a href="https://www.worldpop.org" target="_blank">worldpop.org</a>.<br>
    Mapa base: © colaboradores de OpenStreetMap. Elaborado con Python (geopandas, rasterio, rasterstats y folium).
  </footer>
</main>
</body>
</html>
"""

(RAIZ / "index.html").write_text(pagina, encoding="utf-8")
print(f"Tablero guardado en: {RAIZ / 'index.html'} ({(RAIZ / 'index.html').stat().st_size / 1024**2:.1f} MB)")
