"""Herhangi bir konum için modelin konum özniteliklerini YEREL olarak hesaplar.

Uygulama çalışırken GEE veya harita API'si çağrılmaz (yönerge şartı). Kaynaklar repodadır:
  - data/rasters/<öznitelik>.tif     : GEE öznitelikleri, 100 m, EPSG:32636
  - data/processed/osm_katmanlar.gpkg: OSM katmanları (yol, okul, hastane, sanayi, demiryolu, su)

Eğitimdeki değerlerle aynı yöntem kullanılır: GEE değerleri aynı 100 m hücreden okunur, OSM uzaklıkları
en yakın nesneye olan düz uzaklıktır (metre, UTM 36N), şehir merkezi Alaaddin Tepesi'dir.

Kullanım:
    from utils.ozellik import ozellik_hesapla
    df = ozellik_hesapla([37.87], [32.49])           # bir veya çok nokta
    df = ozellik_hesapla(lat, lon, yeni_nesne={"dist_okul": [(32.50, 37.86)]})  # senaryo: yeni okul
"""
from functools import lru_cache
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[2]
RASTER_DIR = ROOT / "data" / "rasters"
OSM_GPKG = ROOT / "data" / "processed" / "osm_katmanlar.gpkg"
CRS = 32636
MERKEZ_LONLAT = (32.4925, 37.8728)  # Alaaddin Tepesi, 02_osm.py ile aynı

GEE_SAYISAL = ["ndvi", "ndbi", "mndwi", "viirs", "yukseklik", "egim", "yapi_payi", "tarim_payi", "yapi_degisim"]
GEE_KATEGORIK = ["arazi_ortusu"]
# OSM katmanları osm_katmanlar.gpkg'deki katman adlarından okunur (02_osm.py ne üretirse o).
# Yeni bir uzaklık katmanı (ör. dist_park, dist_durak) eklendiğinde bu dosyada değişiklik gerekmez.
import pyogrio  # noqa: E402

OSM_KATMANLAR = sorted(ad for ad, _ in pyogrio.list_layers(OSM_GPKG) if ad.startswith("dist_"))
_TR = Transformer.from_crs(4326, CRS, always_xy=True)


@lru_cache(maxsize=1)
def _rasterlar():
    out = {}
    for ad in GEE_SAYISAL + GEE_KATEGORIK:
        with rasterio.open(RASTER_DIR / f"{ad}.tif") as r:
            out[ad] = (r.read(1), r.transform)
    return out


@lru_cache(maxsize=1)
def _osm():
    out = {}
    for ad in OSM_KATMANLAR:
        g = gpd.read_file(OSM_GPKG, layer=ad).to_crs(CRS)
        geoms = g.geometry.values
        out[ad] = (shapely.STRtree(geoms), geoms)
    return out


def _utm(lat, lon):
    x, y = _TR.transform(np.asarray(lon, float), np.asarray(lat, float))
    return np.atleast_1d(x), np.atleast_1d(y)


def raster_oku(x, y):
    """UTM x, y dizileri için GEE özniteliklerini döndürür (alan dışı = NaN)."""
    sonuc = {}
    for ad, (arr, tr) in _rasterlar().items():
        col, row = ~tr * (x, y)
        col, row = np.floor(col).astype(int), np.floor(row).astype(int)
        ic = (row >= 0) & (row < arr.shape[0]) & (col >= 0) & (col < arr.shape[1])
        v = np.full(len(x), np.nan, dtype="float64")
        v[ic] = arr[row[ic], col[ic]]
        sonuc[ad] = v
    return sonuc


def osm_uzaklik(x, y, yeni_nesne=None):
    """En yakın OSM nesnesine uzaklık (m). yeni_nesne: {"dist_okul": [(lon, lat), ...]} senaryo için."""
    pts = shapely.points(x, y)
    sonuc = {}
    for ad, (agac, geoms) in _osm().items():
        _, d = agac.query_nearest(pts, return_distance=True, all_matches=False)
        if yeni_nesne and yeni_nesne.get(ad):
            lon, lat = zip(*yeni_nesne[ad])
            nx, ny = _utm(lat, lon)
            yeni = shapely.points(nx, ny)
            d = np.minimum(d, shapely.distance(pts[:, None], yeni[None, :]).min(axis=1))
        sonuc[ad] = d
    mx, my = _utm([MERKEZ_LONLAT[1]], [MERKEZ_LONLAT[0]])
    sonuc["dist_merkez"] = np.hypot(x - mx[0], y - my[0])
    return sonuc


def ozellik_hesapla(lat, lon, yeni_nesne=None):
    """Enlem/boylam (WGS84) için konum özniteliklerini DataFrame olarak döndürür."""
    x, y = _utm(lat, lon)
    df = pd.DataFrame({**osm_uzaklik(x, y, yeni_nesne), **raster_oku(x, y)})
    df["arazi_ortusu"] = df["arazi_ortusu"].round().astype("Int64").astype(str)
    return df
