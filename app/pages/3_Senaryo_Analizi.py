import folium
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium

from utils.data_loader import load_listings
from utils.layout import render_header
from utils.predictor import get_model_state, predict_point

st.set_page_config(page_title="Senaryo Analizi", layout="wide")

df_base = load_listings()
model_state = get_model_state(df_base)
df = st.session_state.get("active_df", df_base).copy()

render_header("Senaryo Analizi ")


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp = np.radians(lat2 - lat1)
    dl = np.radians(lon2 - lon1)
    a = np.sin(dp / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2.0) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


tab1, tab2 = st.tabs(
    ["İmar ve Emsal (KAKS) Senaryosu", "Yeni Metro İstasyonu / Park Ekleme"]
)

with tab1:
    labels = [
        f"#{i + 1} | {r['imar_durumu']} | {r['m2']:,.0f} m² | {r['unit_tl_m2']:,.0f} TL/m²"
        for i, r in df.iterrows()
    ]
    sel_idx = st.selectbox(
        "Parsel Seçin", range(len(df)), format_func=lambda i: labels[i]
    )
    row = df.iloc[sel_idx]

    base_kaks = (
        float(row["kaks"])
        if "kaks" in row and pd.notna(row["kaks"])
        else float(model_state["defaults"].get("kaks", 0.30))
    )
    base_input = {
        "latitude": float(row["latitude"]),
        "longitude": float(row["longitude"]),
        "m2": float(row["m2"]),
        "imar_durumu": str(row["imar_durumu"]),
        "tapu_durumu": str(row["tapu_durumu"]),
        "kaks": base_kaks,
    }
    base_pred, base_idx = predict_point(model_state, base_input)

    c_left, c_right = st.columns(2)
    with c_left:
        imar_opts = sorted(df["imar_durumu"].unique().tolist())
        tapu_opts = sorted(df["tapu_durumu"].unique().tolist())
        new_imar = st.selectbox(
            "Yeni İmar Durumu",
            imar_opts,
            index=imar_opts.index(base_input["imar_durumu"]),
        )
        new_tapu = st.selectbox(
            "Yeni Tapu Durumu",
            tapu_opts,
            index=tapu_opts.index(base_input["tapu_durumu"]),
        )
    with c_right:
        new_kaks = st.slider(
            "Yeni Emsal (KAKS)", 0.0, 3.0, min(max(base_kaks, 0.0), 3.0), 0.05
        )
        new_m2 = st.number_input(
            "Parsel Alanı (m²)",
            min_value=50.0,
            max_value=500000.0,
            value=base_input["m2"],
            step=50.0,
        )

    scen_input = dict(base_input)
    scen_input.update(
        {
            "imar_durumu": new_imar,
            "tapu_durumu": new_tapu,
            "kaks": new_kaks,
            "m2": new_m2,
        }
    )
    scen_pred, scen_idx = predict_point(model_state, scen_input)
    delta_pct = ((scen_pred - base_pred) / base_pred) * 100.0

    m1, m2_c, m3, m4 = st.columns(4)
    m1.metric("Mevcut Tahmin", f"{base_pred:,.0f} TL/m²")
    m2_c.metric("Senaryo Tahmini", f"{scen_pred:,.0f} TL/m²", f"{delta_pct:+.1f}%")
    m3.metric("Fiyat Endeksi", f"{scen_idx:.1f}", f"{scen_idx - base_idx:+.1f}")
    m4.metric(
        "Tahmini Toplam Fark",
        f"{(scen_pred * new_m2) - (base_pred * base_input['m2']):+,.0f} TL",
    )

    chart_df = pd.DataFrame(
        {
            "Durum": ["Mevcut", "Senaryo"],
            "Tahmini Değer (TL/m²)": [base_pred, scen_pred],
        }
    )
    chart_df = pd.DataFrame(
        {
            "Durum": ["Mevcut", "Senaryo"],
            "Tahmini Değer (TL/m²)": [base_pred, scen_pred],
        }
    )
    fig = px.bar(
        chart_df,
        x="Durum",
        y="Tahmini Değer (TL/m²)",
        color="Durum",
        text_auto=".0f",
        color_discrete_map={"Mevcut": "#334155", "Senaryo": "#059669"},
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
    )
    st.plotly_chart(fig, use_container_width=True)

with tab2:
    c1, c2 = st.columns([1.5, 1])
    with c2:
        facility = st.selectbox(
            "Eklenecek Altyapı",
            ["Yeni Metro / Toplu Taşıma İstasyonu", "Yeni Park / Yeşil Alan"],
        )
        radius_m = st.slider("Etki Yarıçapı (metre)", 500, 5000, 2000, 250)
        basemap = st.selectbox(
            "Altlık Harita", ["OpenStreetMap", "Altlıksız (Çevrimdışı)"], key="scen_map"
        )

    with c1:
        st.caption(
            "Yeni metro istasyonu veya park eklemek için haritada bir konuma tıklayın:"
        )
        tiles = None if basemap == "Altlıksız (Çevrimdışı)" else basemap
        smap = folium.Map(
            location=[float(df["latitude"].median()), float(df["longitude"].median())],
            zoom_start=10,
            tiles=tiles,
        )
        map_res = st_folium(smap, width=None, height=420, key="scenario_click_map")

    clicked = map_res.get("last_clicked") if map_res else None
    if clicked:
        n_lat, n_lon = clicked["lat"], clicked["lng"]
        dists = haversine_m(df["latitude"].values, df["longitude"].values, n_lat, n_lon)
        df_s = df.copy()
        df_s["yeni_uzaklik_m"] = dists

        X_before = pd.DataFrame(
            [
                {
                    col: r.get(col, model_state["defaults"].get(col))
                    for col in model_state["features"]
                }
                for _, r in df_s.iterrows()
            ]
        )
        before_preds = model_state["model"].predict(X_before).clip(min=1.0)

        target_keywords = (
            ("transit", "metro", "bus", "durak")
            if "Metro" in facility
            else ("park", "green", "yesil")
        )
        matched_cols = [
            c
            for c in model_state["features"]
            if any(k in c.lower() for k in target_keywords)
        ]

        if matched_cols:
            X_after = X_before.copy()
            for col in matched_cols:
                X_after[col] = np.minimum(X_after[col].values, dists)
            after_preds = model_state["model"].predict(X_after).clip(min=1.0)
            method_note = f"Modelin `{', '.join(matched_cols)}` mesafe özniteliği güncellenerek hesaplandı."
        else:
            max_boost = 0.18 if "Metro" in facility else 0.12
            decay = np.clip(1.0 - (dists / radius_m), 0.0, 1.0)
            after_preds = before_preds * (1.0 + max_boost * decay)
            method_note = "Mesafe öznitelikleri henüz veri setine eklenmediği için uzaklık azalım simülasyonu kullanıldı."

        df_s["onceki_tl_m2"] = before_preds
        df_s["sonraki_tl_m2"] = after_preds
        df_s["artis_yuzde"] = ((after_preds - before_preds) / before_preds) * 100.0
        affected = df_s[df_s["yeni_uzaklik_m"] <= radius_m].sort_values(
            "artis_yuzde", ascending=False
        )

        st.info(f"Seçilen Konum: {n_lat:.5f}, {n_lon:.5f} — {method_note}")
        k1, k2, k3 = st.columns(3)
        k1.metric("Etki Alanındaki Parsel", f"{len(affected)}")
        k2.metric(
            "Ortalama Değer Artışı",
            f"{affected['artis_yuzde'].mean():+.2f}%" if len(affected) else "0.00%",
        )
        k3.metric(
            "Maksimum Değer Artışı",
            f"{affected['artis_yuzde'].max():+.2f}%" if len(affected) else "0.00%",
        )

        if len(affected) > 0:
            st.dataframe(
                affected[
                    [
                        "imar_durumu",
                        "m2",
                        "yeni_uzaklik_m",
                        "onceki_tl_m2",
                        "sonraki_tl_m2",
                        "artis_yuzde",
                    ]
                ],
                use_container_width=True,
            )
        else:
            st.warning(
                "Seçilen yarıçap içinde mevcut ilan noktası bulunamadı. Etki yarıçapını artırın veya merkeze daha yakın bir nokta seçin."
            )
