"""Población por distrito en el departamento del Cusco a partir de WorldPop.

1. Recorta los rasters de WorldPop 2000 y 2020 al departamento del Cusco.
2. Suma la población de cada distrito (GADM nivel 3) en ambos años.
3. Calcula el cambio porcentual 2000-2020 y la densidad (hab/km²).
4. Guarda la tabla en mapas/indicadores.csv y el mapa del cambio en
   mapas/mapa3_raster.png.

Uso (desde la carpeta mapas-zuniga, con el entorno activado):
    python scripts/mapa3_raster.py
"""
import re
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.patches import Patch
from rasterio.mask import mask
from rasterstats import zonal_stats

DEPARTAMENTO = "Cusco"
RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
MAPAS = RAIZ / "mapas"
ANIOS = (2000, 2020)

# Proyección de áreas iguales para Sudamérica (Albers), para medir km² correctamente
ALBERS_SUDAMERICA = (
    "+proj=aea +lat_1=-5 +lat_2=-42 +lat_0=-32 +lon_0=-60 "
    "+x_0=0 +y_0=0 +ellps=aust_SA +units=m +no_defs"
)

# ---- 1. Distritos del departamento ------------------------------------------
distritos = gpd.read_file(DATOS / "gadm41_PER_3.json")
distritos = distritos[distritos["NAME_1"] == DEPARTAMENTO].copy()
# GADM escribe los nombres compuestos sin espacios ("MosocLlacta" -> "Mosoc Llacta")
espaciar = lambda s: re.sub(r"(?<=[a-záéíóúñ])(?=[A-ZÁÉÍÓÚÑ])", " ", s)
distritos["provincia"] = distritos["NAME_2"].map(espaciar)
distritos["distrito"] = distritos["NAME_3"].map(espaciar)
print(f"Distritos de {DEPARTAMENTO} en GADM: {len(distritos)}")

departamento = distritos.dissolve()  # contorno del departamento

# ---- 2. Recortar los rasters al departamento --------------------------------
recortes = {}
for anio in ANIOS:
    origen = DATOS / f"per_ppp_{anio}_1km_Aggregated.tif"
    destino = DATOS / f"per_ppp_{anio}_1km_{DEPARTAMENTO.lower()}.tif"
    with rasterio.open(origen) as src:
        imagen, transformacion = mask(src, departamento.geometry, crop=True, nodata=src.nodata)
        perfil = src.profile.copy()
    perfil.update(height=imagen.shape[1], width=imagen.shape[2], transform=transformacion)
    with rasterio.open(destino, "w", **perfil) as dst:
        dst.write(imagen)
    recortes[anio] = destino
    validos = imagen[imagen != perfil["nodata"]]
    print(f"Raster {anio} recortado: {imagen.shape[2]} x {imagen.shape[1]} celdas, "
          f"población total {validos.sum():,.0f}")

# ---- 3. Población por distrito (estadística zonal) --------------------------
# Se suma el valor de las celdas cuyo centro cae dentro de cada distrito.
for anio, ruta in recortes.items():
    stats = zonal_stats(distritos, str(ruta), stats=["sum", "count"], nodata=-99999)
    distritos[f"pob_{anio}"] = [s["sum"] if s["sum"] is not None else 0.0 for s in stats]
    distritos[f"celdas_{anio}"] = [s["count"] for s in stats]

# ---- 4. Indicadores ---------------------------------------------------------
distritos["area_km2"] = distritos.to_crs(ALBERS_SUDAMERICA).area / 1e6
distritos["cambio_pct"] = np.where(
    distritos["pob_2000"] > 0,
    (distritos["pob_2020"] - distritos["pob_2000"]) / distritos["pob_2000"] * 100,
    np.nan,
)
distritos["densidad_2000"] = distritos["pob_2000"] / distritos["area_km2"]
distritos["densidad_2020"] = distritos["pob_2020"] / distritos["area_km2"]

tabla = distritos[["GID_3", "provincia", "distrito", "area_km2", "pob_2000", "pob_2020",
                   "cambio_pct", "densidad_2000", "densidad_2020", "celdas_2020"]].copy()
tabla = tabla.rename(columns={"celdas_2020": "celdas_raster"})
tabla[["pob_2000", "pob_2020"]] = tabla[["pob_2000", "pob_2020"]].round(0)
tabla[["area_km2", "cambio_pct", "densidad_2000", "densidad_2020"]] = \
    tabla[["area_km2", "cambio_pct", "densidad_2000", "densidad_2020"]].round(2)
tabla = tabla.sort_values(["provincia", "distrito"])
MAPAS.mkdir(exist_ok=True)
tabla.to_csv(MAPAS / "indicadores.csv", index=False, encoding="utf-8")

sin_celdas = tabla[tabla["celdas_raster"] == 0]
print(f"Distritos sin ninguna celda del raster (población 0, cambio vacío): {len(sin_celdas)}")
print(f"Población total 2000: {tabla['pob_2000'].sum():,.0f}")
print(f"Población total 2020: {tabla['pob_2020'].sum():,.0f}")

# ---- 5. Mapa del cambio porcentual ------------------------------------------
# Escala divergente: rojo = pérdida, gris = estable, azul = crecimiento.
CLASES = [  # (mínimo, máximo, etiqueta, color)
    (-np.inf, -20, "Pérdida de más de 20 %", "#c4314b"),
    (-20, -5, "Pérdida de 5 a 20 %", "#f1a1ad"),
    (-5, 5, "Estable (−5 a 5 %)", "#efefef"),
    (5, 20, "Crecimiento de 5 a 20 %", "#9dc8f7"),
    (20, 50, "Crecimiento de 20 a 50 %", "#338ced"),
    (50, np.inf, "Crecimiento de más de 50 %", "#0f4a96"),
]
SIN_DATO = "#bdbdbd"


def color(valor):
    if pd.isna(valor):
        return SIN_DATO
    for minimo, maximo, _, c in CLASES:
        if minimo <= valor < maximo:
            return c
    return SIN_DATO


distritos["color"] = distritos["cambio_pct"].map(color)

fig, ax = plt.subplots(figsize=(8.5, 8.5))
distritos.plot(ax=ax, color=distritos["color"], edgecolor="white", linewidth=0.4)
distritos.dissolve(by="NAME_2").boundary.plot(ax=ax, color="#555555", linewidth=0.8)

leyenda = [Patch(facecolor=c, edgecolor="#999999", linewidth=0.3, label=etq) for _, _, etq, c in CLASES]
if distritos["cambio_pct"].isna().any():
    leyenda.append(Patch(facecolor=SIN_DATO, edgecolor="none", label="Sin dato (distrito menor a una celda)"))
ax.legend(handles=leyenda, title="Cambio de población 2000-2020", loc="lower left",
          frameon=False, fontsize=8, title_fontsize=9)

total_2000, total_2020 = tabla["pob_2000"].sum(), tabla["pob_2020"].sum()
cambio_total = (total_2020 - total_2000) / total_2000 * 100
ax.set_title(f"{DEPARTAMENTO}: cambio de la población por distrito, 2000-2020",
             fontsize=12.5, fontweight="bold", loc="left", pad=22)
miles = lambda n: f"{n:,.0f}".replace(",", " ")  # 1092952 -> "1 092 952"
ax.text(0, 1.012,
        f"Población estimada: {miles(total_2000)} (2000) → {miles(total_2020)} (2020), "
        f"{cambio_total:+.1f} %. Líneas grises: provincias.".replace(".", ",", 1),
        transform=ax.transAxes, fontsize=9, color="#555555")
fig.text(0.06, 0.02,
         "Fuente: WorldPop, población estimada por celda de 1 km (2000 y 2020). Límites: GADM 4.1 "
         f"({len(distritos)} distritos).\nLa población de cada distrito es la suma de las celdas cuyo centro cae dentro de él.",
         fontsize=7, color="#555555", va="bottom")
ax.set_axis_off()
fig.savefig(MAPAS / "mapa3_raster.png", dpi=200, bbox_inches="tight", facecolor="white")
print(f"Tabla guardada en: {MAPAS / 'indicadores.csv'}")
print(f"Mapa guardado en: {MAPAS / 'mapa3_raster.png'}")
