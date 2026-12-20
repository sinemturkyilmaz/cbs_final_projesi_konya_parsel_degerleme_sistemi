"""07_uygulama_izgara.py - Uygulamadaki harita güncellemesi için ızgara özniteliklerini hazırlar.

Çalıştır (repo kökünden, 06'dan sonra):  python notebooks/07_uygulama_izgara.py

Uygulamada model yeniden eğitildiğinde arazi değeri ve fiyat endeksi haritası yeniden hesaplanır.
Öznitelikleri her seferinde hesaplamamak için burada bir kez üretilip saklanır. Çalışma alanı 06 ile
aynıdır; ücretsiz sunucuda hızlı çalışması için 100 m ızgaranın her ikinci hücresi (200 m) alınır.

Çıktı: data/processed/grid_ozellikleri.parquet
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from utils.ozellik import osm_uzaklik, raster_oku  # noqa: E402

with rasterio.open(ROOT / "outputs/fiyat_endeksi_100m.tif") as r:
    alan, tr = np.isfinite(r.read(1)), r.transform
satir, sutun = np.nonzero(alan)
sec = (satir % 2 == 0) & (sutun % 2 == 0)
satir, sutun = satir[sec], sutun[sec]
x, y = tr * (sutun + 0.5, satir + 0.5)

df = pd.DataFrame({**osm_uzaklik(x, y), **raster_oku(x, y)}).astype("float32").round(4)
df.insert(0, "satir", satir.astype("int16"))
df.insert(1, "sutun", sutun.astype("int16"))
assert df.notna().all().all()
df.to_parquet(ROOT / "data/processed/grid_ozellikleri.parquet", index=False, compression="zstd")
print(f"{len(df):,} hücre (200 m aralık) yazıldı.")
