# mapas-zuniga

Mapas de los **compromisos asumidos en espacios de diálogo en el Perú** (datos a junio de 2026) y de la **población del Cusco por distrito** entre 2000 y 2020, hechos con Python.

**Tablero en línea:** https://antoniozurom.github.io/mapas-zuniga/

## Qué hay en este repositorio

### El tablero: `index.html`

Una sola página con cuatro cifras clave y cuatro mapas interactivos de folium, todos con zoom y OpenStreetMap de fondo:

1. **Compromisos en el territorio.** Un punto por compromiso (506). Los puntos que comparten ubicación se agrupan y se separan al acercarse. Al hacer clic se ven el caso, la región y el tipo de compromiso.
2. **¿Dónde se concentran?** Mapa de calor de los mismos puntos.
3. **Compromisos por departamento.** Coropleta; al pasar el cursor se ve el número de compromisos de cada departamento.
4. **Cusco: población y cambio por distrito.** Dos capas que se prenden y se apagan: la grilla de población 2020 (celdas de 1 km) y el cambio de población 2000-2020 por distrito, con sus datos al pasar el cursor.

Cifras clave: 506 compromisos, 27 espacios de diálogo, 16 de 26 departamentos con compromisos y +29,4 % de población en el Cusco entre 2000 y 2020.

### Los tres mapas: carpeta `mapas/`

| Archivo | Qué muestra |
|---|---|
| `mapa1_puntos.html` | Mapa interactivo con un punto por compromiso (506), sobre OpenStreetMap. |
| `mapa2_coropleta.png` | Compromisos por departamento, en cinco rangos; los departamentos sin compromisos en gris (200 ppp). |
| `mapa3_raster.png` | Cusco: cambio porcentual de la población por distrito entre 2000 y 2020 (200 ppp). |
| `indicadores.csv` | Tabla de los 109 distritos del Cusco: área (km²), población 2000 y 2020, cambio porcentual y densidad (hab/km²). |

### El código: carpeta `scripts/`

| Script | Qué hace |
|---|---|
| `descargar_datos.py` | Descarga los cinco archivos de datos a `datos/` y descomprime los .zip. |
| `probar_librerias.py` | Comprueba que las librerías cargan y mide el tamaño del entorno. |
| `mapa1_puntos.py` | Genera `mapas/mapa1_puntos.html`. |
| `mapa2_coropleta.py` | Cuenta los compromisos por departamento, los une a GADM y genera `mapas/mapa2_coropleta.png`. |
| `mapa3_raster.py` | Recorta los rasters de WorldPop al Cusco, calcula los indicadores por distrito y genera `mapas/indicadores.csv` y `mapas/mapa3_raster.png`. |
| `tablero.py` | Genera `index.html`. |

## Fuentes

Todos los archivos se descargaron el **2 de diciembre de 2026**. La carpeta `datos/` no se sube al repositorio: se vuelve a descargar con `scripts/descargar_datos.py`.

| Dato | Fuente | Dirección |
|---|---|---|
| Compromisos en espacios de diálogo (junio de 2026) | Plataforma Nacional de Datos Abiertos del Perú | https://www.datosabiertos.gob.pe/sites/default/files/Compromisos%20Abiertos%20en%20Espacios%20de%20Dialogo_Jun2026.csv |
| Límites departamentales | GADM 4.1, nivel 1 | https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_1.json.zip |
| Límites distritales | GADM 4.1, nivel 3 | https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_3.json.zip |
| Población 2000 (celdas de 1 km) | WorldPop | https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2000/PER/per_ppp_2000_1km_Aggregated.tif |
| Población 2020 (celdas de 1 km) | WorldPop | https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PER/per_ppp_2020_1km_Aggregated.tif |
| Mapa base | © colaboradores de OpenStreetMap | https://www.openstreetmap.org |

## Errores encontrados al verificar los datos

### En las coordenadas del CSV de compromisos

| Problema | Filas | Detalle | Tratamiento |
|---|---|---|---|
| Latitud que no se puede leer como número | 29 (ID 374 a 431) | Puno, Melgar (Umachiri/Ayaviri/Cupi/Llalli): la latitud está escrita `?-14.8818`, con un signo de interrogación delante. | Corregida: se quitó el `?`. |
| Puntos fuera del Perú | 13 (entre ID 13 y 47) | Loreto, Loreto, Tigre: latitud `3.48972`, positiva, que cae en Colombia. | Corregida: se cambió a `-3.48972`. Conviene confirmarlo con la fuente. |
| Coordenadas copiadas de otra fila | 3 (ID 387 a 399) | Puno, Azángaro, Asillo: tienen las coordenadas de Áncash, Bolognesi, Aquia (-77.145, -10.0744). | **Sin corregir.** En los mapas de puntos aparecen en Áncash. |
| Punto en el departamento vecino | 20 (ID 60 a 79) | Ucayali, Atalaya, "TODOS": el punto cae en Junín, cerca del límite. | Sin corregir; parece un punto de referencia aproximado. |
| Punto en el departamento vecino | 1 (ID 149) | Cusco, Espinar, Coporaque: el punto cae en Arequipa, cerca del límite. | Sin corregir. |

Además:

- Las coordenadas son aproximadas: los 506 compromisos caen en solo 61 ubicaciones distintas, que parecen ser el centro del distrito y no el lugar exacto de cada compromiso.
- El CSV está codificado en latin-1 (no en UTF-8) y separado por punto y coma.
- El conteo por departamento (mapa 2 y coropleta del tablero) usa la columna REGIÓN y no las coordenadas, de modo que los errores anteriores no lo afectan.

### En los límites y la población

- **Nombres distintos entre tablas.** El CSV escribe "ÁNCASH", "LA LIBERTAD" y "SAN MARTIN"; GADM escribe "Ancash", "LaLibertad" y "SanMartín". Se unieron con una clave sin tildes ni espacios; las 16 regiones del CSV encontraron su departamento.
- **Distritos desactualizados.** GADM 4.1 tiene 109 distritos para el Cusco; los distritos creados después están incluidos dentro de los antiguos.
- **Pequeña diferencia de totales.** La suma de la población por distrito (1 092 952 en 2000) es 0,4 % mayor que el total del raster recortado (1 088 790), probablemente por superposiciones menores entre polígonos de GADM.
- **Distritos pequeños.** La población de cada distrito es la suma de las celdas de 1 km cuyo centro cae dentro de él; en los distritos más pequeños (el menor tiene 5 celdas) los cambios extremos deben leerse con cautela.

## Cómo reproducirlo

Requiere Python 3.14 (geopandas aún no funciona con Python 3.15 en Windows).

```
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts\descargar_datos.py
python scripts\mapa1_puntos.py
python scripts\mapa2_coropleta.py
python scripts\mapa3_raster.py
python scripts\tablero.py
```
