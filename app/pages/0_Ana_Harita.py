import folium
import numpy as np
import pandas as pd
import streamlit as st
from folium.plugins import HeatMap
from streamlit_folium import st_folium

from utils.data_loader import load_grid, load_listings
from utils.layout import render_header
from utils.predictor import get_model_state, predict_point

df_base = load_listings()
model_state = get_model_state(df_base)
df = st.session_state.get("active_df", df_base)
grid_df = load_grid()

render_header("Etkileşimli Arsa Değerleme ve Arazi Fiyat Endeksi Haritası")

with st.sidebar:
    st.markdown("### Harita Ayarları")
    basemap = st.selectbox(
        "Altlık Harita",
        ["OpenStreetMap", "Altlıksız (Çevrimdışı)"],
    )
    show_points = st.checkbox("İlan Noktalarını Göster", value=True)
    show_index_heat = st.checkbox("Arazi Fiyat Endeksi Haritası", value=True)

    st.markdown("### Tıklanan Nokta Varsayılanları")
    imar_opts = sorted(df["imar_grup"].unique().tolist())
    tapu_opts = sorted(df["tapu_durumu"].unique().tolist())
    sel_imar = st.selectbox(
        "İmar Grubu",
        imar_opts,
        index=imar_opts.index("konut") if "konut" in imar_opts else 0,
    )
    sel_tapu = st.selectbox(
        "Tapu Durumu",
        tapu_opts,
        index=tapu_opts.index("müstakil") if "müstakil" in tapu_opts else 0,
    )
    sel_m2 = st.number_input(
        "Parsel Alanı (m²)", min_value=50, max_value=500000, value=500, step=50
    )
    sel_kaks = st.number_input(
        "Emsal (KAKS)", min_value=0.0, max_value=5.0, value=0.30, step=0.05
    )

    st.divider()
    st.caption(
        f"Model: {model_state['model_name']} ({model_state['version']}) | "
        f"R²: {model_state['r2']:.3f} | RMSE: {model_state['rmse']:,.0f} TL/m²"
    )

ref_price = model_state.get("index_ref_price", model_state["median_price"])
df_map = df.copy()
df_map["fiyat_endeksi"] = (df_map["unit_tl_m2"] / ref_price) * 100.0


def index_color(idx: float) -> str:
    if idx < 85:
        return "#2b83ba"
    if idx <= 115:
        return "#fdae61"
    return "#d7191c"


col_map, col_info = st.columns([2.2, 1])

with col_map:
    center = [float(df_map["latitude"].median()), float(df_map["longitude"].median())]
    tiles = None if basemap == "Altlıksız (Çevrimdışı)" else basemap
    m = folium.Map(location=center, zoom_start=10, tiles=tiles)

    if show_index_heat:
        if grid_df is not None and {"latitude", "longitude", "price_index"}.issubset(
            grid_df.columns
        ):
            g_plot = grid_df[["latitude", "longitude", "price_index"]].dropna()
            if len(g_plot) > 12000:
                g_plot = g_plot.sample(12000, random_state=42)
            heat_data = g_plot.values.tolist()
        else:
            heat_data = df_map[
                ["latitude", "longitude", "fiyat_endeksi"]
            ].values.tolist()
        HeatMap(heat_data, radius=14, blur=12, max_zoom=13).add_to(m)

    if show_points:
        for _, r in df_map.iterrows():
            popup_html = (
                f"<b>İmar Grubu:</b> {r['imar_grup']}<br>"
                f"<b>Tapu:</b> {r['tapu_durumu']}<br>"
                f"<b>Alan:</b> {r['m2']:,.0f} m²<br>"
                f"<b>Birim Fiyat:</b> {r['unit_tl_m2']:,.0f} TL/m²<br>"
                f"<b>Fiyat Endeksi:</b> {r['fiyat_endeksi']:.1f}"
            )
            folium.CircleMarker(
                location=[r["latitude"], r["longitude"]],
                radius=5,
                color=index_color(r["fiyat_endeksi"]),
                fill=True,
                fill_opacity=0.85,
                popup=folium.Popup(popup_html, max_width=240),
            ).add_to(m)

    map_out = st_folium(m, width=None, height=560)

    st.markdown(
        "**Arazi Fiyat Endeksi Göstergesi (Medyan = 100):** "
        "<span style='color:#2b83ba'>●</span> < 85 (Medyan Altı) &nbsp;&nbsp; "
        "<span style='color:#fdae61'>●</span> 85 – 115 (Medyan Civarı) &nbsp;&nbsp; "
        "<span style='color:#d7191c'>●</span> > 115 (Yüksek Değer)",
        unsafe_allow_html=True,
    )

with col_info:
    st.markdown("### Konum Değerleme Sonucu")
    st.metric("Referans Medyan (Endeks = 100)", f"{ref_price:,.0f} TL/m²")

    clicked = map_out.get("last_clicked") if map_out else None
    if clicked:
        lat, lon = clicked["lat"], clicked["lng"]
        pred_m2, p_idx = predict_point(
            model_state,
            {
                "latitude": lat,
                "longitude": lon,
                "m2": sel_m2,
                "imar_grup": sel_imar,
                "tapu_durumu": sel_tapu,
                "kaks": sel_kaks,
            },
        )
        st.success(f"Seçilen Konum: {lat:.5f}, {lon:.5f}")
        st.metric("Tahmini Birim Değer", f"{pred_m2:,.0f} TL/m²")
        st.metric("Tahmini Toplam Değer", f"{pred_m2 * sel_m2:,.0f} TL")
        st.metric("Arazi Fiyat Endeksi", f"{p_idx:.1f}")

        dists = np.hypot(df_map["latitude"] - lat, df_map["longitude"] - lon)
        nearest = df_map.loc[dists.idxmin()]
        st.markdown("**En Yakın İlan Özeti**")
        st.write(
            {
                "İmar Grubu": nearest["imar_grup"],
                "Tapu Durumu": nearest["tapu_durumu"],
                "Alan (m²)": f"{nearest['m2']:,.0f}",
                "Birim Fiyat (TL/m²)": f"{nearest['unit_tl_m2']:,.0f}",
                "Fiyat Endeksi": f"{nearest['fiyat_endeksi']:.1f}",
            }
        )
    else:
        st.info("Değer tahmini görmek için haritada herhangi bir konuma tıklayın.")
