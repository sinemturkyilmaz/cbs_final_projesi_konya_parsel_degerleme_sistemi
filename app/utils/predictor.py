import json
from datetime import datetime
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import streamlit as st
from sklearn.base import clone
from sklearn.metrics import r2_score, root_mean_squared_error
from sklearn.model_selection import GroupKFold, PredefinedSplit, cross_val_predict

from utils.data_loader import clean_arazi_ortusu, map_imar_grup
from utils.harita import endeks_hesapla
from utils.ozellik import _utm, ozellik_hesapla

ROOT_DIR = Path(__file__).resolve().parents[2]
MODEL_PATH = ROOT_DIR / "models" / "best_model.joblib"
META_PATH = ROOT_DIR / "models" / "model_metadata.json"

BLOK_M = 5000  # 05_model.py ile aynı mekânsal blok boyutu


def _extract_spatial_features(lat: float, lon: float) -> dict:
    raw = ozellik_hesapla(float(lat), float(lon))
    if isinstance(raw, pd.DataFrame):
        feats = raw.iloc[0].to_dict()
    elif isinstance(raw, pd.Series):
        feats = raw.to_dict()
    else:
        feats = dict(raw)
    if "arazi_ortusu" in feats:
        feats["arazi_ortusu"] = clean_arazi_ortusu(feats["arazi_ortusu"])
    return feats


def prepare_training_df(df: pd.DataFrame) -> pd.DataFrame:
    """Yeni yüklenen satırların imar grubunu, konum özniteliklerini ve x/y koordinatını tamamlar."""
    d = df.copy()
    if "imar_grup" not in d.columns:
        d["imar_grup"] = np.nan
    d["imar_grup"] = d["imar_grup"].fillna(d["imar_durumu"]).apply(map_imar_grup)
    for c in ("kaks", "gabari"):
        d[c] = pd.to_numeric(d[c], errors="coerce") if c in d.columns else np.nan

    eksik = d.index[d["dist_merkez"].isna()] if "dist_merkez" in d.columns else d.index
    if len(eksik):
        feats = ozellik_hesapla(
            d.loc[eksik, "latitude"].values, d.loc[eksik, "longitude"].values
        )
        for c in feats.columns:
            if c not in d.columns:
                d[c] = np.nan
            if c == "arazi_ortusu":
                d[c] = d[c].astype(object)
            d.loc[eksik, c] = feats[c].values
        x, y = _utm(
            d.loc[eksik, "latitude"].values, d.loc[eksik, "longitude"].values
        )
        d.loc[eksik, "x"], d.loc[eksik, "y"] = x, y
    d["arazi_ortusu"] = d["arazi_ortusu"].apply(clean_arazi_ortusu)
    return d.reset_index(drop=True)


def _model_taslagi():
    """Yayımlanan modelle aynı yapı ve hiperparametreler, eğitilmemiş hâliyle."""
    return clone(joblib.load(MODEL_PATH))


def _blok_katmanlari(d: pd.DataFrame, bloklar: pd.Series) -> np.ndarray:
    """Her satırın CV katmanı. Başlangıç verisindeki bloklar 05_model.py'deki katmanında kalır.

    Katmanlar her eğitimde yeniden karılsaydı R² yalnızca bu yüzden belirgin biçimde oynar,
    güncelleme öncesi ve sonrası karşılaştırılamazdı. Yeni bloklar en küçük katmana eklenir.
    """
    ilk = d["point_id"].notna().values
    cv = GroupKFold(n_splits=5, shuffle=True, random_state=42)
    ilk_blok = bloklar[ilk].values
    katman = {}
    for k, (_, test) in enumerate(cv.split(ilk_blok, groups=ilk_blok)):
        katman.update({b: k for b in ilk_blok[test]})
    boyut = pd.Series(ilk_blok).map(katman).value_counts().reindex(range(5), fill_value=0)
    for b, n in bloklar[~ilk].value_counts(sort=False).items():
        if b not in katman:
            katman[b] = int(boyut.idxmin())
        boyut[katman[b]] += n
    return bloklar.map(katman).values


def train_model(df: pd.DataFrame, version: str = "v1.0") -> dict:
    """05_model.py ile aynı öznitelik, model ve mekânsal blok CV ile eğitir.

    Doğruluk aynı yöntemle ölçüldüğü için güncelleme öncesi ve sonrası karşılaştırılabilir.
    """
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    num_cols, cat_cols = meta["numeric_columns"], meta["categorical_columns"]
    features = meta["feature_columns"]

    d = prepare_training_df(df)
    X, y = d[features], d["unit_tl_m2"].values
    bloklar = (
        (d["x"] // BLOK_M).astype(int).astype(str)
        + "_"
        + (d["y"] // BLOK_M).astype(int).astype(str)
    )
    pipe = _model_taslagi()
    cv = PredefinedSplit(_blok_katmanlari(d, bloklar))
    oof_preds = cross_val_predict(pipe, X, y, cv=cv)
    pipe.fit(X, y)

    endeks_dizi, index_ref = endeks_hesapla(pipe, features)

    defaults = {c: float(d[c].median()) for c in num_cols}
    defaults.update({c: str(d[c].mode().iloc[0]) for c in cat_cols})
    return {
        "model": pipe,
        "features": features,
        "num_cols": num_cols,
        "cat_cols": cat_cols,
        "defaults": defaults,
        "r2": float(r2_score(y, oof_preds)),
        "rmse": float(root_mean_squared_error(y, oof_preds)),
        "version": version,
        "trained_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "median_price": float(np.median(y)),
        "index_ref_price": index_ref,
        "endeks_dizi": endeks_dizi,
        "n_rows": int(len(d)),
        "model_name": f"{meta['model_name']} (Yeniden Eğitildi)",
    }


def get_model_state(df: pd.DataFrame) -> dict:
    if "model_state" in st.session_state:
        return st.session_state["model_state"]

    if MODEL_PATH.exists() and META_PATH.exists():
        pipe = joblib.load(MODEL_PATH)
        meta = json.loads(META_PATH.read_text(encoding="utf-8"))
        num_cols = meta.get("numeric_columns", [])
        cat_cols = meta.get("categorical_columns", [])
        features = meta.get("feature_columns", num_cols + cat_cols)

        defaults = {}
        for c in num_cols:
            if c in df.columns and pd.notna(df[c].median()):
                defaults[c] = float(df[c].median())
            else:
                defaults[c] = np.nan
        for c in cat_cols:
            if c in df.columns and not df[c].mode().empty:
                defaults[c] = str(df[c].mode().iloc[0])
            else:
                defaults[c] = "konut"

        median_price = float(meta.get("median_unit_price", df["unit_tl_m2"].median()))
        index_ref = float(meta.get("index_reference_tl_m2", median_price))

        state = {
            "model": pipe,
            "features": features,
            "num_cols": num_cols,
            "cat_cols": cat_cols,
            "defaults": defaults,
            "r2": float(meta.get("r2", 0.0)),
            "rmse": float(meta.get("rmse", 0.0)),
            "version": meta.get("version", "v1.0"),
            "trained_at": meta.get("trained_at", "-"),
            "median_price": median_price,
            "index_ref_price": index_ref,
            "n_rows": int(meta.get("n_rows", len(df))),
            "model_name": meta.get("model_name", "Random Forest"),
        }
    else:
        st.error("Model dosyası bulunamadı: models/best_model.joblib")
        st.stop()

    st.session_state["model_state"] = state
    st.session_state["active_df"] = df.copy()
    return state


def predict_point(model_state: dict, input_values: dict) -> tuple[float, float]:
    row = {}
    if "latitude" in input_values and "longitude" in input_values:
        row.update(
            _extract_spatial_features(
                input_values["latitude"], input_values["longitude"]
            )
        )

    for k, v in input_values.items():
        if k == "imar_durumu" and "imar_grup" not in input_values:
            row["imar_grup"] = map_imar_grup(v)
        elif k == "imar_grup":
            row["imar_grup"] = map_imar_grup(v)
        elif k == "arazi_ortusu":
            row["arazi_ortusu"] = clean_arazi_ortusu(v)
        else:
            row[k] = v

    X_row = {}
    for col in model_state["features"]:
        val = row.get(col, model_state["defaults"].get(col, np.nan))
        if col == "arazi_ortusu":
            val = clean_arazi_ortusu(val)
        X_row[col] = val

    X_new = pd.DataFrame([X_row])
    pred_tl_m2 = float(max(model_state["model"].predict(X_new)[0], 1.0))
    ref_price = model_state.get("index_ref_price", model_state["median_price"])
    price_index = (pred_tl_m2 / ref_price) * 100.0
    return pred_tl_m2, price_index


def classify_fair_price(
    asking_total: float, predicted_total: float, tolerance: float = 0.15
) -> tuple[str, float]:
    diff_pct = ((asking_total - predicted_total) / predicted_total) * 100.0
    if asking_total < predicted_total * (1 - tolerance):
        return "Ucuz", diff_pct
    if asking_total > predicted_total * (1 + tolerance):
        return "Pahalı", diff_pct
    return "Makul", diff_pct
