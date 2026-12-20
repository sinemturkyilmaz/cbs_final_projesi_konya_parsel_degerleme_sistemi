import json
import pandas as pd
import streamlit as st

from utils.data_loader import load_listings
from utils.layout import render_header
from utils.harita import LEJANT_HTML, aktif_endeks, endeks_katmani
from utils.ozellik import ozellik_hesapla
from utils.predictor import get_model_state, prepare_training_df, train_model

st.set_page_config(page_title="Veri Yükleme ve Yeniden Eğitme", layout="wide")

df_base = load_listings()
model_state = get_model_state(df_base)
active_df = st.session_state.get("active_df", df_base).copy()

render_header("Yeni Veri Yükleme ve Eğitilmiş Modeli Güncelleme")

REQUIRED_COLS = ["latitude", "longitude", "m2", "fiyat", "imar_durumu", "tapu_durumu"]

sample_df = pd.DataFrame(
    [
        {
            "latitude": 37.8715,
            "longitude": 32.4846,
            "m2": 650,
            "fiyat": 2600000,
            "imar_durumu": "konut",
            "tapu_durumu": "müstakil",
            "kaks": 0.40,
            "gabari": 9.5,
        },
        {
            "latitude": 37.9120,
            "longitude": 32.5110,
            "m2": 3200,
            "fiyat": 4100000,
            "imar_durumu": "tarla",
            "tapu_durumu": "müstakil",
            "kaks": None,
            "gabari": None,
        },
    ]
)

sample_geojson = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [r["longitude"], r["latitude"]],
            },
            "properties": {
                k: (None if pd.isna(v) else v)
                for k, v in r.items()
                if k not in ("latitude", "longitude")
            },
        }
        for _, r in sample_df.iterrows()
    ],
}

with st.expander("1. Veri Şablonunu İndir (CSV / GeoJSON)", expanded=False):
    st.caption("Yeni ilan yüklerken aşağıdaki şablon sütunlarını kullanabilirsiniz.")
    t1, t2 = st.columns(2)
    t1.download_button(
        "CSV Şablonunu İndir",
        sample_df.to_csv(index=False).encode("utf-8-sig"),
        "yeni_ilan_sablon.csv",
        "text/csv",
    )
    t2.download_button(
        "GeoJSON Şablonunu İndir",
        json.dumps(sample_geojson, ensure_ascii=False, indent=2).encode("utf-8"),
        "yeni_ilan_sablon.geojson",
        "application/geo+json",
    )

st.divider()
st.markdown("### 2. Yeni Veri Yükle ve Doğrula (CSV veya GeoJSON)")
uploaded = st.file_uploader(
    "Şablona uygun CSV veya GeoJSON dosyası seçin",
    type=["csv", "geojson", "json"],
    key=f"yukleme_{st.session_state.get('yukleme_no', 0)}",
)


def parse_uploaded_file(file) -> pd.DataFrame:
    name = file.name.lower()
    if name.endswith(".csv"):
        return pd.read_csv(file, sep=None, engine="python", encoding="utf-8-sig")
    raw = json.load(file)
    if raw.get("type") != "FeatureCollection" or "features" not in raw:
        raise ValueError("GeoJSON dosyası geçerli bir FeatureCollection olmalıdır.")
    rows = []
    for feat in raw["features"]:
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or []
        if geom.get("type") != "Point" or len(coords) < 2:
            raise ValueError(
                "GeoJSON içindeki tüm öğeler Point geometrisine sahip olmalıdır."
            )
        props = dict(feat.get("properties") or {})
        props["longitude"] = coords[0]
        props["latitude"] = coords[1]
        rows.append(props)
    return pd.DataFrame(rows)


def validate_dataframe(df_in: pd.DataFrame) -> list[str]:
    errors = []
    missing = [c for c in REQUIRED_COLS if c not in df_in.columns]
    if missing:
        errors.append(f"Eksik zorunlu sütunlar: {', '.join(missing)}")
        return errors

    for col in ["latitude", "longitude", "m2", "fiyat"]:
        df_in[col] = pd.to_numeric(df_in[col], errors="coerce")
        bad_rows = df_in.index[df_in[col].isna()].tolist()
        if bad_rows:
            errors.append(
                f"`{col}` sütununda sayısal olmayan veya boş değer var (satırlar: {[i + 1 for i in bad_rows[:5]]})."
            )

    for col in ["imar_durumu", "tapu_durumu"]:
        bad_rows = df_in.index[
            df_in[col].isna() | (df_in[col].astype(str).str.strip() == "")
        ].tolist()
        if bad_rows:
            errors.append(
                f"`{col}` sütunu boş bırakılamaz (satırlar: {[i + 1 for i in bad_rows[:5]]})."
            )

    if not errors:
        bad_lat = df_in.index[~df_in["latitude"].between(36.0, 42.5)].tolist()
        bad_lon = df_in.index[~df_in["longitude"].between(26.0, 45.0)].tolist()
        if bad_lat:
            errors.append(
                f"Enlem (latitude) Türkiye sınırları (36.0–42.5) dışında (satırlar: {[i + 1 for i in bad_lat[:5]]})."
            )
        if bad_lon:
            errors.append(
                f"Boylam (longitude) Türkiye sınırları (26.0–45.0) dışında (satırlar: {[i + 1 for i in bad_lon[:5]]})."
            )
        if not bad_lat and not bad_lon:
            feats = ozellik_hesapla(df_in["latitude"].values, df_in["longitude"].values)
            disarida = df_in.index[feats["ndvi"].isna().values].tolist()
            if disarida:
                errors.append(
                    "Koordinat çalışma alanının (Konya) dışında; bu konum için öznitelik "
                    f"katmanı yok (satırlar: {[i + 1 for i in disarida[:5]]})."
                )

        bad_m2 = df_in.index[df_in["m2"] <= 0].tolist()
        bad_fiyat = df_in.index[df_in["fiyat"] <= 0].tolist()
        if bad_m2:
            errors.append(
                f"`m2` değeri 0'dan büyük olmalıdır (satırlar: {[i + 1 for i in bad_m2[:5]]})."
            )
        if bad_fiyat:
            errors.append(
                f"`fiyat` değeri 0'dan büyük olmalıdır (satırlar: {[i + 1 for i in bad_fiyat[:5]]})."
            )

    return errors


validated_df = None
if uploaded is not None:
    try:
        new_df = parse_uploaded_file(uploaded)
        new_df = new_df.drop(
            columns=[
                c for c in ["url", "URL", "ilan_no", "İlan No"] if c in new_df.columns
            ],
            errors="ignore",
        )
        errs = validate_dataframe(new_df)
        if errs:
            for e in errs:
                st.error(e)
        else:
            new_df["unit_tl_m2"] = new_df["fiyat"] / new_df["m2"]
            for c in ["imar_durumu", "tapu_durumu"]:
                new_df[c] = new_df[c].astype(str).str.strip().str.lower()
            validated_df = new_df
            st.success(f"{len(validated_df)} adet yeni ilan başarıyla doğrulandı.")
            st.dataframe(validated_df, use_container_width=True)
    except Exception as exc:
        st.error(f"Dosya okunurken hata oluştu: {exc}")

st.divider()
st.markdown("### 3. Modeli Yeniden Eğit ve Sonuçları Karşılaştır")

if "egitim_mesaji" in st.session_state:
    st.success(st.session_state.pop("egitim_mesaji"))

c1, c2, c3, c4 = st.columns(4)
c1.metric("Mevcut Sürüm", model_state["version"])
c2.metric("Eğitim Tarihi", model_state["trained_at"])
c3.metric("R² Skoru", f"{model_state['r2']:.4f}")
c4.metric("RMSE", f"{model_state['rmse']:,.0f} TL/m²")

if validated_df is not None and st.button(
    "Yeni Verilerle Modeli Yeniden Eğit", type="primary"
):
    prev_state = dict(model_state)
    combined_df = prepare_training_df(
        pd.concat([active_df, validated_df], ignore_index=True)
    )

    try:
        major, minor = prev_state["version"].lstrip("v").split(".")
        next_version = f"v{major}.{int(minor) + 1}"
    except Exception:
        next_version = "v1.1"

    with st.spinner("Model eğitiliyor ve haritalar yenileniyor, lütfen bekleyin..."):
        new_state = train_model(combined_df, version=next_version)

    st.session_state["model_state"] = new_state
    st.session_state["active_df"] = combined_df
    st.session_state["retrain_comparison"] = (prev_state, new_state)

    st.session_state["yukleme_no"] = st.session_state.get("yukleme_no", 0) + 1
    st.session_state["egitim_mesaji"] = (
        f"Model {next_version} sürümüne güncellendi. Harita ve tahmin sayfaları bu oturumda yeni modeli kullanıyor."
    )
    st.rerun()

if "retrain_comparison" in st.session_state:
    prev_s, new_s = st.session_state["retrain_comparison"]
    comp_df = pd.DataFrame(
        [
            {
                "Durum": "Güncelleme Öncesi",
                "Sürüm": prev_s["version"],
                "Tarih": prev_s["trained_at"],
                "Veri Sayısı": prev_s["n_rows"],
                "R²": round(prev_s["r2"], 4),
                "RMSE (TL/m²)": round(prev_s["rmse"], 2),
                "Endeks Referansı (TL/m²)": round(prev_s["index_ref_price"], 1),
            },
            {
                "Durum": "Güncelleme Sonrası",
                "Sürüm": new_s["version"],
                "Tarih": new_s["trained_at"],
                "Veri Sayısı": new_s["n_rows"],
                "R²": round(new_s["r2"], 4),
                "RMSE (TL/m²)": round(new_s["rmse"], 2),
                "Endeks Referansı (TL/m²)": round(new_s["index_ref_price"], 1),
            },
        ]
    )
    st.markdown("#### Güncelleme Öncesi ve Sonrası Model Doğruluğu")
    st.dataframe(comp_df, use_container_width=True)
    st.caption(
        "R² ve RMSE iki sürümde de aynı yöntemle ve aynı blok gruplarıyla ölçülür (5 km bloklarla mekânsal "
        "çapraz doğrulama). Skor, çok pahalı birkaç parselden güçlü etkilenir; az sayıda ilan eklendiğinde belirgin oynayabilir."
    )

    st.markdown("#### Güncelleme Öncesi ve Sonrası Arazi Fiyat Endeksi Haritası")
    for kolon, durum, s in zip(st.columns(2), ("Öncesi", "Sonrası"), (prev_s, new_s)):
        kolon.image(
            endeks_katmani(aktif_endeks(s))[0], caption=f"{durum} ({s['version']})"
        )
    st.markdown(LEJANT_HTML, unsafe_allow_html=True)
