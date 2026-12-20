import json
import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from utils.data_loader import load_listings
from utils.layout import render_header
from utils.predictor import classify_fair_price, get_model_state

st.set_page_config(page_title="Arama ve Filtreleme", layout="wide")

df_base = load_listings()
model_state = get_model_state(df_base)
df = st.session_state.get("active_df", df_base).copy()

render_header("İlan Arama, Filtreleme ve Değerleme Sonuçlarını İndirme")

X_all = pd.DataFrame(
    [
        {
            col: row.get(col, model_state["defaults"].get(col))
            for col in model_state["features"]
        }
        for _, row in df.iterrows()
    ]
)
df["tahmin_tl_m2"] = model_state["model"].predict(X_all).clip(min=1.0)
df["tahmin_toplam_tl"] = df["tahmin_tl_m2"] * df["m2"]
df["fiyat_endeksi"] = (df["tahmin_tl_m2"] / model_state["index_ref_price"]) * 100.0

results = [
    classify_fair_price(ask, pred, tolerance=0.15)
    for ask, pred in zip(df["fiyat"], df["tahmin_toplam_tl"])
]
df["deger_sinifi"] = [r[0] for r in results]
df["fark_yuzde"] = [r[1] for r in results]

with st.sidebar:
    st.markdown("### Filtreler")
    min_fiyat, max_fiyat = int(df["fiyat"].min()), int(df["fiyat"].max())
    budget = st.slider(
        "Bütçe Aralığı (TL)", min_fiyat, max_fiyat, (min_fiyat, max_fiyat), step=50000
    )

    min_m2, max_m2 = int(df["m2"].min()), int(df["m2"].max())
    area = st.slider("Alan Aralığı (m²)", min_m2, max_m2, (min_m2, max_m2), step=50)

    imar_opts = sorted(df["imar_durumu"].unique().tolist())
    sel_imar = st.multiselect("İmar Durumu", imar_opts, default=imar_opts)

    sinif_opts = ["Ucuz", "Makul", "Pahalı"]
    sel_sinif = st.multiselect("Değer Sınıfı", sinif_opts, default=sinif_opts)

    basemap = st.selectbox("Altlık Harita", ["OpenStreetMap", "Altlıksız (Çevrimdışı)"])

filtered = (
    df[
        (df["fiyat"].between(budget[0], budget[1]))
        & (df["m2"].between(area[0], area[1]))
        & (df["imar_durumu"].isin(sel_imar))
        & (df["deger_sinifi"].isin(sel_sinif))
    ]
    .sort_values("fark_yuzde", ascending=True)
    .reset_index(drop=True)
)

m1, m2_col, m3, m4 = st.columns(4)
m1.metric("Eşleşen İlan", f"{len(filtered)}")
m2_col.metric("Ucuz", f"{(filtered['deger_sinifi'] == 'Ucuz').sum()}")
m3.metric("Makul", f"{(filtered['deger_sinifi'] == 'Makul').sum()}")
m4.metric("Pahalı", f"{(filtered['deger_sinifi'] == 'Pahalı').sum()}")

color_map = {"Ucuz": "#1a9641", "Makul": "#2b83ba", "Pahalı": "#d7191c"}

if len(filtered) > 0:
    tiles = None if basemap == "Altlıksız (Çevrimdışı)" else basemap
    fmap = folium.Map(
        location=[
            float(filtered["latitude"].median()),
            float(filtered["longitude"].median()),
        ],
        zoom_start=10,
        tiles=tiles,
    )
    for _, r in filtered.iterrows():
        popup_html = (
            f"<b>Sınıf:</b> {r['deger_sinifi']} ({r['fark_yuzde']:+.1f}%)<br>"
            f"<b>İmar:</b> {r['imar_durumu']} | <b>Alan:</b> {r['m2']:,.0f} m²<br>"
            f"<b>İstenen:</b> {r['fiyat']:,.0f} TL<br>"
            f"<b>Tahmini:</b> {r['tahmin_toplam_tl']:,.0f} TL<br>"
            f"<b>Fiyat Endeksi:</b> {r['fiyat_endeksi']:.1f}"
        )
        folium.CircleMarker(
            location=[r["latitude"], r["longitude"]],
            radius=6,
            color=color_map.get(r["deger_sinifi"], "#333333"),
            fill=True,
            fill_opacity=0.85,
            popup=folium.Popup(popup_html, max_width=260),
        ).add_to(fmap)

    st_folium(fmap, width=None, height=460)
else:
    st.warning("Seçilen filtrelere uyan ilan bulunamadı.")

st.markdown("### En Uygun Değerli Seçenekler (Fiyat Avantajına Göre Sıralı)")
show_cols = [
    c
    for c in [
        "imar_durumu",
        "tapu_durumu",
        "m2",
        "fiyat",
        "unit_tl_m2",
        "tahmin_tl_m2",
        "tahmin_toplam_tl",
        "fiyat_endeksi",
        "deger_sinifi",
        "fark_yuzde",
    ]
    if c in filtered.columns
]
st.dataframe(filtered[show_cols], use_container_width=True)

csv_bytes = filtered.to_csv(index=False).encode("utf-8-sig")
features_geo = [
    {
        "type": "Feature",
        "geometry": {
            "type": "Point",
            "coordinates": [float(r["longitude"]), float(r["latitude"])],
        },
        "properties": {col: (None if pd.isna(r[col]) else r[col]) for col in show_cols},
    }
    for _, r in filtered.iterrows()
]
geojson_bytes = json.dumps(
    {"type": "FeatureCollection", "features": features_geo},
    ensure_ascii=False,
    indent=2,
).encode("utf-8")

d1, d2 = st.columns(2)
d1.download_button(
    "Sonuçları CSV Olarak İndir", csv_bytes, "degerleme_sonuclari.csv", "text/csv"
)
d2.download_button(
    "Sonuçları GeoJSON Olarak İndir",
    geojson_bytes,
    "degerleme_sonuclari.geojson",
    "application/geo+json",
)
