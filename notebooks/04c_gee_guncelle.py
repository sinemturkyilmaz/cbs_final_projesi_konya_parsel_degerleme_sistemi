"""04c_gee_guncelle.py - value_points.csv'de koordinatı değişen ilanların GEE özniteliklerini günceller.

Çalıştır (repo kökünden):  python notebooks/04c_gee_guncelle.py

GEE'yi yeniden çalıştırmak gerekmez: data/rasters/*.tif, GEE'den dışa aktarılan aynı 100 m ızgaradır.
Her nokta, GEE'deki sampleRegions ile aynı hücreden okunur (koordinatı değişmeyen noktalarda sonuç
birebir aynı çıkar; betik bunu kontrol eder). Sadece koordinatı değişen satırlar güncellenir.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from utils.ozellik import _utm, raster_oku  # noqa: E402

BANDS = ["ndvi", "ndbi", "mndwi", "viirs", "yukseklik", "egim",
         "yapi_payi", "tarim_payi", "arazi_ortusu", "yapi_degisim"]

vp = pd.read_csv(ROOT / "data/processed/value_points.csv")
eski = pd.read_csv(ROOT / "data/processed/gee_features.csv").set_index("point_id")

x, y = _utm(vp["latitude"].values, vp["longitude"].values)
yeni = pd.DataFrame(raster_oku(x, y), index=vp["point_id"])[BANDS]
assert yeni.notna().all().all(), "Raster alanı dışında kalan nokta var"

fark = (yeni - eski.loc[yeni.index, BANDS]).abs().max(axis=1)
degisen = fark[fark > 1e-4].index.tolist()
print("Öznitelikleri değişen point_id:", degisen)

guncel = eski.copy()
guncel.loc[degisen, BANDS] = yeni.loc[degisen, BANDS].values
guncel = guncel.loc[vp["point_id"]].reset_index()
assert (guncel.loc[guncel["point_id"].isin(degisen), "arazi_ortusu"] != 80).all(), "Su yüzeyine düşen nokta var"
# Sadece değişen satırları yeniden yaz; diğer satırlar GEE'nin yazdığı haliyle (aynı metin) kalır
yol = ROOT / "data/processed/gee_features.csv"
satirlar = yol.read_text(encoding="utf-8").splitlines()
for i, satir in enumerate(satirlar[1:], start=1):
    pid = int(satir.split(",", 1)[0])
    if pid in degisen:
        r = guncel.loc[guncel["point_id"] == pid].iloc[0]
        satirlar[i] = ",".join([str(pid)] + [repr(float(np.float32(r[b]))) for b in BANDS])
yol.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
print(guncel[guncel["point_id"].isin(degisen)].round(4).to_string(index=False))
