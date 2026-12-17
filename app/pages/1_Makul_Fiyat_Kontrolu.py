import folium
import streamlit as st
from streamlit_folium import st_folium

from utils.data_loader import load_listings
from utils.layout import render_header
from utils.predictor import classify_fair_price, get_model_state, predict_point

st.set_page_config(page_title="Makul Fiyat Kontrolü", layout="wide")

df_base = load_listings()
model_state = get_model_state(df_base)
df = st.session_state.get("active_df", df_base)

render_header("Alıcılar İçin Makul Fiyat Kontrolü")

mode = st.radio(
    "Kontrol Yöntemi",
    ["Yeni İlan / Konum Gir", "Mevcut İlandan Seç"],
    horizontal=True,
)
tolerance = st.sidebar.slider("Makul Fiyat Toleransı (±%)", 5, 30, 15, 1) / 100.0

imar_opts = sorted(df["imar_durumu"].unique().tolist())
tapu_opts = sorted(df["tapu_durumu"].unique().tolist())

if mode == "Mevcut İlandan Seç":
    labels = [
        f"#{i + 1} | {r['imar_durumu']} | {r['m2']:,.0f} m² | {r['fiyat']:,.0f} TL"
        for i, r in df.iterrows()
    ]
    sel_idx = st.selectbox(
        "İlan Seçin", range(len(df)), format_func=lambda i: labels[i]
    )
    row = df.iloc[sel_idx]

    lat = float(row["latitude"])
    lon = float(row["longitude"])
    m2 = float(row["m2"])
    imar = str(row["imar_durumu"])
    tapu = str(row["tapu_durumu"])
    kaks = (
        float(row["kaks"])
        if "kaks" in row and not (row["kaks"] != row["kaks"])
        else model_state["defaults"].get("kaks", 0.30)
    )
    asking_total = float(row["fiyat"])
else:
    col_m, col_f = st.columns([1.2, 1])
    with col_m:
        st.caption("Haritaya tıklayarak arsa konumunu seçebilirsiniz:")
        m = folium.Map(
            location=[float(df["latitude"].median()), float(df["longitude"].median())],
            zoom_start=10,
            tiles="OpenStreetMap",
        )
        m_out = st_folium(m, width=None, height=360)
        clicked = m_out.get("last_clicked") if m_out else None

    default_lat = clicked["lat"] if clicked else float(df["latitude"].median())
    default_lon = clicked["lng"] if clicked else float(df["longitude"].median())

    with col_f:
        lat = st.number_input(
            "Enlem (Latitude)", value=float(default_lat), format="%.5f"
        )
        lon = st.number_input(
            "Boylam (Longitude)", value=float(default_lon), format="%.5f"
        )
        imar = st.selectbox("İmar Durumu", imar_opts)
        tapu = st.selectbox("Tapu Durumu", tapu_opts)
        m2 = st.number_input(
            "Parsel Alanı (m²)",
            min_value=50.0,
            max_value=500000.0,
            value=1000.0,
            step=50.0,
        )
        kaks = st.number_input(
            "Emsal (KAKS)", min_value=0.0, max_value=5.0, value=0.30, step=0.05
        )
        asking_total = st.number_input(
            "İstenen Toplam Fiyat (TL)",
            min_value=10000.0,
            max_value=1000000000.0,
            value=2000000.0,
            step=50000.0,
        )

pred_m2, price_idx = predict_point(
    model_state,
    {
        "latitude": lat,
        "longitude": lon,
        "m2": m2,
        "imar_durumu": imar,
        "tapu_durumu": tapu,
        "kaks": kaks,
    },
)
predicted_total = pred_m2 * m2
label, diff_pct = classify_fair_price(
    asking_total, predicted_total, tolerance=tolerance
)

st.divider()
c1, c2, c3, c4 = st.columns(4)
c1.metric("İstenen Fiyat", f"{asking_total:,.0f} TL")
c2.metric("Tahmini Değer", f"{predicted_total:,.0f} TL")
c3.metric("Tahmini Birim Değer", f"{pred_m2:,.0f} TL/m²")
c4.metric("Fark", f"{diff_pct:+.1f}%")

if label == "Ucuz":
    st.success(
        f"Değerlendirme: **UCUZ** — İstenen fiyat, tahmini değerin %{abs(diff_pct):.1f} altında (Fiyat Endeksi: {price_idx:.1f})."
    )
elif label == "Makul":
    st.info(
        f"Değerlendirme: **MAKUL** — İstenen fiyat, ±%{int(tolerance*100)} tolerans aralığında (Fiyat Endeksi: {price_idx:.1f})."
    )
else:
    st.error(
        f"Değerlendirme: **PAHALI** — İstenen fiyat, tahmini değerin %{diff_pct:.1f} üzerinde (Fiyat Endeksi: {price_idx:.1f})."
    )
