"""Mapa coroplético: número de compromisos por departamento.

Cuenta los compromisos del CSV según la columna REGIÓN, los une a los límites
departamentales de GADM (nivel 1) y guarda el mapa en mapas/mapa2_coropleta.png.

Uso (desde la carpeta mapas-zuniga, con el entorno activado):
    python scripts/mapa2_coropleta.py
"""
import unicodedata
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import Patch

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "datos" / "Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv"
GADM = RAIZ / "datos" / "gadm41_PER_1.json"
SALIDA = RAIZ / "mapas" / "mapa2_coropleta.png"


def clave(nombre: str) -> str:
    """Normaliza un nombre para unir tablas: sin tildes, sin espacios, en mayúsculas.
    Así 'ÁNCASH' (CSV) coincide con 'Ancash' (GADM) y 'LA LIBERTAD' con 'LaLibertad'."""
    sin_tildes = unicodedata.normalize("NFKD", str(nombre)).encode("ascii", "ignore").decode()
    return sin_tildes.replace(" ", "").upper().strip()


# ---- 1. Contar compromisos por departamento ---------------------------------
# Se usa la región declarada en el CSV, no las coordenadas, que tienen errores.
compromisos = pd.read_csv(CSV, encoding="latin-1", sep=";")
conteo = compromisos.groupby("REGIÓN").size().rename("compromisos").reset_index()
conteo["clave"] = conteo["REGIÓN"].map(clave)

# ---- 2. Unir a los límites de GADM ------------------------------------------
deptos = gpd.read_file(GADM)
deptos["clave"] = deptos["NAME_1"].map(clave)
deptos = deptos.merge(conteo[["clave", "compromisos"]], on="clave", how="left")

# Comprobar que todas las regiones del CSV encontraron su departamento
sin_pareja = set(conteo["clave"]) - set(deptos["clave"])
if sin_pareja:
    raise ValueError(f"Regiones del CSV que no coinciden con GADM: {sin_pareja}")

# Nombres legibles (GADM escribe algunos sin espacios)
NOMBRES = {"LaLibertad": "La Libertad", "MadredeDios": "Madre de Dios",
           "SanMartín": "San Martín", "LimaProvince": "Lima Metropolitana"}
deptos["nombre"] = deptos["NAME_1"].replace(NOMBRES)

# ---- 3. Clasificar en rangos -------------------------------------------------
# Escala secuencial de un solo tono (azul): más oscuro = más compromisos.
CLASES = [  # (mínimo, máximo, etiqueta, color)
    (1, 10, "1 a 10", "#cce3fd"),
    (11, 20, "11 a 20", "#84b9f3"),
    (21, 50, "21 a 50", "#338ced"),
    (51, 100, "51 a 100", "#1b64be"),
    (101, 10_000, "Más de 100", "#0e3d7e"),
]
SIN_DATOS = "#d9d9d9"


def color(n):
    if pd.isna(n):
        return SIN_DATOS
    for minimo, maximo, _, c in CLASES:
        if minimo <= n <= maximo:
            return c
    return SIN_DATOS


deptos["color"] = deptos["compromisos"].map(color)

# ---- 4. Dibujar el mapa ------------------------------------------------------
fig, ax = plt.subplots(figsize=(7.5, 9.5))
deptos.plot(ax=ax, color=deptos["color"], edgecolor="white", linewidth=0.8)

# Etiqueta con el número de compromisos en cada departamento con datos
for _, d in deptos.dropna(subset=["compromisos"]).iterrows():
    punto = d.geometry.representative_point()
    oscuro = d["compromisos"] > 20
    ax.annotate(f"{int(d['compromisos'])}", xy=(punto.x, punto.y), ha="center", va="center",
                fontsize=8, fontweight="bold", color="white" if oscuro else "#1a1a1a")

leyenda = [Patch(facecolor=c, edgecolor="none", label=etq) for _, _, etq, c in CLASES]
leyenda.append(Patch(facecolor=SIN_DATOS, edgecolor="none", label="Sin compromisos registrados"))
ax.legend(handles=leyenda, title="Número de compromisos", loc="lower left",
          frameon=False, fontsize=8.5, title_fontsize=9)

total = int(deptos["compromisos"].sum())
con_datos = int(deptos["compromisos"].notna().sum())
ax.set_title("Compromisos asumidos en espacios de diálogo, por departamento",
             fontsize=12.5, fontweight="bold", loc="left", pad=22)
ax.text(0, 1.012, f"{total} compromisos en {con_datos} de 26 departamentos · junio de 2026",
        transform=ax.transAxes, fontsize=9.5, color="#555555")
fig.text(0.06, 0.03,
         "Fuente: Plataforma Nacional de Datos Abiertos, «Compromisos abiertos en espacios de diálogo» (junio de 2026).\n"
         "Límites departamentales: GADM 4.1. Departamento según la columna REGIÓN del registro.",
         fontsize=7, color="#555555", va="bottom")
ax.set_axis_off()

SALIDA.parent.mkdir(exist_ok=True)
fig.savefig(SALIDA, dpi=200, bbox_inches="tight", facecolor="white")
print(f"Compromisos contados: {total} en {con_datos} departamentos")
print(conteo.sort_values("compromisos", ascending=False)[["REGIÓN", "compromisos"]].to_string(index=False))
print(f"Mapa guardado en: {SALIDA}")
