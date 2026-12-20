"""Arazi fiyat endeksi haritası: başlangıç haritasını okur, yeni modelle haritayı yeniden hesaplar."""

from pathlib import Path

import folium
import numpy as np
import pandas as pd
import rasterio
import streamlit as st
from pyproj import Transformer

ROOT_DIR = Path(__file__).resolve().parents[2]
ENDEKS_TIF = ROOT_DIR / "outputs" / "fiyat_endeksi_100m.tif"
GRID_OZELLIK = ROOT_DIR / "data" / "processed" / "grid_ozellikleri.parquet"

# 06_grid_tahmin.py ile aynı referans parsel ve endeks sınıfları
REFERANS = {
    "imar_grup": "konut",
    "tapu_durumu": "müstakil",
    "m2": 500.0,
    "kaks": np.nan,
    "gabari": np.nan,
}
SINIRLAR = [50, 80, 120, 200]
RENKLER = ["#2c7bb6", "#abd9e9", "#ffffbf", "#fdae61", "#d7191c"]
ETIKETLER = [
    "< 50 (çok düşük)",
    "50–80 (düşük)",
    "80–120 (orta)",
    "120–200 (yüksek)",
    "> 200 (çok yüksek)",
]
LEJANT_HTML = "<b>Arazi Fiyat Endeksi (çalışma alanı medyanı = 100)</b><br>" + " &nbsp; ".join(
    f"<span style='display:inline-block;width:13px;height:13px;background:{r};"
    f"border:1px solid #555;vertical-align:-2px'></span> {e}"
    for r, e in zip(RENKLER, ETIKETLER)
)


def endeks_rengi(endeks: float) -> str:
    return RENKLER[int(np.digitize(endeks, SINIRLAR))]


@st.cache_data
def baslangic_endeksi() -> np.ndarray:
    """Yayımlanan modelin 100 m endeks haritası."""
    with rasterio.open(ENDEKS_TIF) as r:
        return r.read(1)


@st.cache_data
def _donusum() -> tuple:
    with rasterio.open(ENDEKS_TIF) as r:
        return tuple(r.transform)[:6], r.shape


def endeks_hesapla(model, features: list[str]) -> tuple[np.ndarray, float]:
    """Modeli tüm çalışma alanında çalıştırır. Döner: (200 m endeks dizisi, referans TL/m²)."""
    g = pd.read_parquet(GRID_OZELLIK)
    X = g.drop(columns=["satir", "sutun"])
    X["arazi_ortusu"] = X["arazi_ortusu"].round().astype(int).astype(str)
    for k, v in REFERANS.items():
        X[k] = v
    X = X[features]
    tahmin = np.concatenate(
        [model.predict(X.iloc[i : i + 50_000]) for i in range(0, len(X), 50_000)]
    )
    referans = float(np.median(tahmin))
    (_, shape) = _donusum()
    dizi = np.full(((shape[0] + 1) // 2, (shape[1] + 1) // 2), np.nan, dtype="float32")
    dizi[g["satir"].values // 2, g["sutun"].values // 2] = tahmin / referans * 100
    return dizi, referans


@st.cache_data(max_entries=4)
def endeks_katmani(dizi: np.ndarray, genislik: int = 1000) -> tuple[np.ndarray, list]:
    """Endeks dizisini sınıf renkleriyle web haritasına (EPSG:3857) oturan RGBA görüntüye çevirir."""
    tr, (H, W) = _donusum()
    tr = rasterio.Affine(*tr)
    adim = round(W / dizi.shape[1])  # 1 = 100 m dizi, 2 = 200 m dizi
    r, c = np.nonzero(np.isfinite(dizi))
    xs, ys = tr * (np.array([c.min(), c.max() + 1]) * adim, np.array([r.min(), r.max() + 1]) * adim)
    merc = Transformer.from_crs(32636, 3857, always_xy=True)
    mx, my = merc.transform(np.tile(xs, 2), np.repeat(ys, 2))
    x0, x1, y0, y1 = mx.min(), mx.max(), my.min(), my.max()
    yukseklik = int(genislik * (y1 - y0) / (x1 - x0))
    gx, gy = np.meshgrid(
        x0 + (np.arange(genislik) + 0.5) * (x1 - x0) / genislik,
        y1 - (np.arange(yukseklik) + 0.5) * (y1 - y0) / yukseklik,
    )
    ux, uy = merc.transform(gx, gy, direction="INVERSE")
    col, row = ~tr * (ux, uy)
    col, row = np.floor(col / adim).astype(int), np.floor(row / adim).astype(int)
    ic = (row >= 0) & (row < dizi.shape[0]) & (col >= 0) & (col < dizi.shape[1])
    deger = np.full(gx.shape, np.nan)
    deger[ic] = dizi[row[ic], col[ic]]

    palet = np.array([[int(h[i : i + 2], 16) for i in (1, 3, 5)] for h in RENKLER], "uint8")
    dolu = np.isfinite(deger)
    rgba = np.zeros((*deger.shape, 4), "uint8")
    rgba[dolu, :3] = palet[np.digitize(deger[dolu], SINIRLAR)]
    rgba[dolu, 3] = 255
    geri = Transformer.from_crs(3857, 4326, always_xy=True)
    (lon0, lon1), (lat0, lat1) = geri.transform([x0, x1], [y0, y1])
    return rgba, [[lat0, lon0], [lat1, lon1]]


def aktif_endeks(model_state: dict) -> np.ndarray:
    """Yeniden eğitim yapıldıysa yeni harita, yapılmadıysa yayımlanan harita."""
    yeni = model_state.get("endeks_dizi")
    return baslangic_endeksi() if yeni is None else yeni


def endeks_katmani_ekle(m: folium.Map, dizi: np.ndarray, opacity: float = 0.6) -> None:
    rgba, sinirlar = endeks_katmani(dizi)
    folium.raster_layers.ImageOverlay(
        rgba, bounds=sinirlar, opacity=opacity, name="Arazi Fiyat Endeksi"
    ).add_to(m)
