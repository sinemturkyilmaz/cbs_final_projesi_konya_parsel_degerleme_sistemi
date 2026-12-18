"""06_grid_tahmin.py - En iyi modelle tüm çalışma alanı için arazi değeri (TL/m²) ve fiyat endeksi haritası.

Çalıştır (repo kökünden):  python notebooks/06_grid_tahmin.py

- Izgara: GEE rasterlarıyla aynı 100 m ızgara (EPSG:32636). Öznitelikler her hücre için
  app/utils/ozellik.py ile hesaplanır (uygulamadaki tıklama ile aynı fonksiyon).
- Çalışma alanı: ilanların 5 km çevresi (ilansız uzak bölgelere ekstrapolasyonu önlemek için),
  su yüzeyleri (WorldCover sınıf 80) hariç.
- Referans parsel: her hücre için aynı parsel varsayılır (konut imarlı, müstakil tapulu, 500 m²),
  böylece haritadaki farklar yalnızca konumdan gelir.
- Fiyat endeksi: hücre tahmini / çalışma alanı medyanı x 100 (medyan = 100).

Çıktı: outputs/arazi_degeri_tl_m2_100m.tif, outputs/fiyat_endeksi_100m.tif,
       outputs/arazi_degeri_harita.png, outputs/fiyat_endeksi_harita.png,
       data/processed/grid_predictions.parquet (uygulama için, 100 m hücre merkezleri)
"""
import json
import sys
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd
import rasterio
import shapely
from matplotlib.colors import BoundaryNorm, ListedColormap, LogNorm
from pyproj import Transformer

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from utils.ozellik import osm_uzaklik, raster_oku  # noqa: E402

OUT = ROOT / "outputs"
TAMPON_M = 5000
REFERANS = {"imar_grup": "konut", "tapu_durumu": "müstakil", "m2": 500.0, "kaks": np.nan, "gabari": np.nan}

model = joblib.load(ROOT / "models/best_model.joblib")
meta = json.loads((ROOT / "models/model_metadata.json").read_text(encoding="utf-8"))
vp = pd.read_csv(ROOT / "data/processed/value_points.csv")
vp = vp[~vp["point_id"].isin(meta["excluded_point_ids"])]

# ---------------------------------------------------------------- 1) Izgara ve çalışma alanı maskesi
with rasterio.open(ROOT / "data/rasters/arazi_ortusu.tif") as r:
    lc, tr, profil = r.read(1), r.transform, r.profile
H, W = lc.shape
cols, rows = np.meshgrid(np.arange(W), np.arange(H))
xs, ys = tr * (cols + 0.5, rows + 0.5)

alan = shapely.union_all(shapely.buffer(shapely.points(vp["x"].values, vp["y"].values), TAMPON_M))
ic = shapely.contains_xy(alan, xs, ys) & (lc != 80) & np.isfinite(lc)
x, y = xs[ic], ys[ic]
print(f"Izgara {W}x{H}, çalışma alanında {ic.sum():,} hücre ({ic.sum() / 100:,.0f} km²)")

# ---------------------------------------------------------------- 2) Öznitelikler ve tahmin
X = pd.DataFrame({**osm_uzaklik(x, y), **raster_oku(x, y)})
X["arazi_ortusu"] = X["arazi_ortusu"].round().astype(int).astype(str)
for k, v in REFERANS.items():
    X[k] = v
X = X[meta["feature_columns"]]
tahmin = np.concatenate([model.predict(X.iloc[i:i + 200_000]) for i in range(0, len(X), 200_000)])
medyan = float(np.median(tahmin))
endeks = tahmin / medyan * 100
meta["index_reference_tl_m2"] = round(medyan, 1)
meta["index_note"] = ("Fiyat endeksi = tahmin_tl_m2 / index_reference_tl_m2 x 100. Referans, 100 m ızgaradaki "
                      "referans parsel (500 m² konut, müstakil) tahminlerinin medyanıdır.")
(ROOT / "models/model_metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Tahmin TL/m²: medyan {medyan:,.0f}, %5 {np.percentile(tahmin, 5):,.0f}, %95 {np.percentile(tahmin, 95):,.0f}")

# ---------------------------------------------------------------- 3) GeoTIFF
p = profil.copy()
p.update(count=1, dtype="float32", nodata=np.nan, compress="deflate", predictor=3, tiled=True,
         blockxsize=256, blockysize=256)
for ad, deger in [("arazi_degeri_tl_m2_100m", tahmin), ("fiyat_endeksi_100m", endeks)]:
    a = np.full((H, W), np.nan, dtype="float32")
    a[ic] = deger
    with rasterio.open(OUT / f"{ad}.tif", "w", **p) as d:
        d.write(a, 1)
        d.update_tags(referans_parsel=json.dumps(REFERANS, ensure_ascii=False, default=str),
                      model=meta["model_name"], medyan_tl_m2=f"{medyan:.1f}")

# ---------------------------------------------------------------- 4) Uygulama için tablo
lon, lat = Transformer.from_crs(32636, 4326, always_xy=True).transform(x, y)
grid = pd.DataFrame({"latitude": lat.round(5), "longitude": lon.round(5),
                     "tahmin_tl_m2": tahmin.round(0).astype("float32"),
                     "price_index": endeks.round(1).astype("float32")})
grid.to_parquet(ROOT / "data/processed/grid_predictions.parquet", index=False)

# ---------------------------------------------------------------- 5) Haritalar
ext = [tr.c, tr.c + W * tr.a, tr.f + H * tr.e, tr.f]
a = np.full((H, W), np.nan)
a[ic] = tahmin
fig, ax = plt.subplots(figsize=(12, 9))
im = ax.imshow(a, extent=ext, cmap="viridis", norm=LogNorm(vmin=np.percentile(tahmin, 2), vmax=np.percentile(tahmin, 98)))
ax.scatter(vp["x"], vp["y"], s=4, c="red", label="İlanlar")
plt.colorbar(im, ax=ax, fraction=0.03, label="Tahmini arazi değeri (TL/m², log ölçek)")
ax.set_title(f"Tahmini arazi değeri - {meta['model_name']} (referans: 500 m² konut imarlı, müstakil)")
ax.legend(loc="lower left"); ax.set_xlabel("x (UTM 36N, m)"); ax.set_ylabel("y (m)")
fig.savefig(OUT / "arazi_degeri_harita.png", dpi=130, bbox_inches="tight")

sinir = [0, 50, 80, 120, 200, 1e9]
etiket = ["< 50 (çok düşük)", "50-80 (düşük)", "80-120 (orta)", "120-200 (yüksek)", "> 200 (çok yüksek)"]
renk = ListedColormap(["#2c7bb6", "#abd9e9", "#ffffbf", "#fdae61", "#d7191c"])
e = np.full((H, W), np.nan)
e[ic] = endeks
fig, ax = plt.subplots(figsize=(12, 9))
ax.imshow(e, extent=ext, cmap=renk, norm=BoundaryNorm(sinir, renk.N))
from matplotlib.patches import Patch  # noqa: E402
ax.legend(handles=[Patch(color=renk(i), label=t) for i, t in enumerate(etiket)],
          title="Fiyat endeksi (medyan = 100)", loc="lower right")
ax.set_title("Arazi fiyat endeksi (100 m ızgara)")
ax.set_xlabel("x (UTM 36N, m)"); ax.set_ylabel("y (m)")
fig.savefig(OUT / "fiyat_endeksi_harita.png", dpi=130, bbox_inches="tight")
print("Bitti.")
