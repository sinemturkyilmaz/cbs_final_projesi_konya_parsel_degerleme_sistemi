"""GEE çıktılarını kontrol eder. Çalıştır: python notebooks/04b_gee_kontrol.py
Beklenen dosyalar:
  data/processed/gee_features.csv     (GEE'den indirilen)
  data/rasters/<öznitelik>.tif         (GEE'den inen gee_features_100m.tif'in
                                       bant bant, kayıpsız sıkıştırılmış halleri;
                                       tek dosya 129 MB olduğu için GitHub'a sığmıyordu)
Hata varsa assert ile durur; her şey yolundaysa özet basar."""
import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer

BANDS = ["ndvi", "ndbi", "mndwi", "viirs", "yukseklik", "egim",
         "yapi_payi", "tarim_payi", "arazi_ortusu", "yapi_degisim"]
ARALIK = {"ndvi": (-1, 1), "ndbi": (-1, 1), "mndwi": (-1, 1), "viirs": (0, 500),
          "yukseklik": (0, 4000), "egim": (0, 90), "yapi_payi": (0, 1),
          "tarim_payi": (0, 1), "arazi_ortusu": (10, 100), "yapi_degisim": (-1, 1)}

vp = pd.read_csv("data/processed/value_points.csv")
g = pd.read_csv("data/processed/gee_features.csv")

# 1) Sütunlar ve satırlar
assert list(g.columns) == ["point_id"] + BANDS, f"Sütunlar farklı: {list(g.columns)}"
assert g["point_id"].is_unique, "Tekrar eden point_id var"
eksik = set(vp["point_id"]) - set(g["point_id"])
assert not eksik, f"GEE'de olmayan noktalar: {sorted(eksik)}"
assert len(g) == len(vp), f"{len(g)} satır var, {len(vp)} bekleniyordu"

# 2) Boş değer ve aralık
bos = g[BANDS].isna().sum()
assert bos.sum() == 0, f"Boş değerler:\n{bos[bos > 0]}"
for b, (lo, hi) in ARALIK.items():
    assert g[b].between(lo, hi).all(), f"{b} aralık dışı: {g.loc[~g[b].between(lo, hi), ['point_id', b]]}"

# 3) Raster ile tutarlılık: noktaları rasterden okuyup CSV ile karşılaştır
tr = Transformer.from_crs(4326, 32636, always_xy=True)
x, y = tr.transform(vp["longitude"].values, vp["latitude"].values)
sutunlar = []
for b in BANDS:
    with rasterio.open(f"data/rasters/{b}.tif") as r:
        assert r.crs.to_epsg() == 32636, f"{b}.tif CRS {r.crs}"
        assert r.res == (100.0, 100.0), f"{b}.tif çözünürlük {r.res}"
        sutunlar.append(np.array([v[0] for v in r.sample(zip(x, y))]))
oku = np.column_stack(sutunlar)
rs = pd.DataFrame(oku, columns=BANDS)
rs["point_id"] = vp["point_id"].values
m = g.merge(rs, on="point_id", suffixes=("_csv", "_tif"))
fark = {b: float(np.nanmax(np.abs(m[f"{b}_csv"] - m[f"{b}_tif"]))) for b in BANDS}
print("CSV ile raster arasındaki en büyük fark:", {k: round(v, 5) for k, v in fark.items()})
assert all(v < 1e-3 for v in fark.values()), "CSV ve raster tutarsız (piksel hizalaması farklı olabilir)"

print(f"\nTAMAM: {len(g)} nokta, {len(BANDS)} öznitelik, boş değer yok, raster ile tutarlı.")
print(g[BANDS].describe().round(3).T[["mean", "min", "max"]])
