import json
from datetime import datetime
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import streamlit as st
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import r2_score, root_mean_squared_error
from sklearn.model_selection import KFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from utils.data_loader import clean_arazi_ortusu, map_imar_grup
from utils.ozellik import ozellik_hesapla

ROOT_DIR = Path(__file__).resolve().parents[2]
MODEL_PATH = ROOT_DIR / "models" / "best_model.joblib"
META_PATH = ROOT_DIR / "models" / "model_metadata.json"

EXCLUDED_COLS = {
    "point_id",
    "latitude",
    "longitude",
    "fiyat",
    "unit_tl_m2",
    "ilan_tarihi",
    "toplama_tarihi",
    "kimden",
    "x",
    "y",
    "imar_durumu",
}

CAT_CANDIDATES = ["imar_grup", "tapu_durumu", "arazi_ortusu"]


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


def get_feature_columns(df: pd.DataFrame) -> tuple[list[str], list[str]]:
    cat_cols = [c for c in CAT_CANDIDATES if c in df.columns]
    num_cols = [
        c
        for c in df.columns
        if c not in EXCLUDED_COLS
        and c not in cat_cols
        and pd.api.types.is_numeric_dtype(df[c])
    ]
    return num_cols, cat_cols


def train_model(df: pd.DataFrame, version: str = "v1.0") -> dict:
    df_work = df.copy()
    if "imar_grup" not in df_work.columns and "imar_durumu" in df_work.columns:
        df_work["imar_grup"] = df_work["imar_durumu"].apply(map_imar_grup)
    elif "imar_grup" in df_work.columns:
        df_work["imar_grup"] = df_work["imar_grup"].apply(map_imar_grup)

    spatial_check_col = "dist_merkez" if "dist_merkez" in df_work.columns else None
    if spatial_check_col:
        missing_mask = df_work[spatial_check_col].isna()
        for idx in df_work.index[missing_mask]:
            feats = _extract_spatial_features(
                df_work.at[idx, "latitude"], df_work.at[idx, "longitude"]
            )
            for k, v in feats.items():
                if k in df_work.columns and pd.isna(df_work.at[idx, k]):
                    df_work.at[idx, k] = v

    if "arazi_ortusu" in df_work.columns:
        df_work["arazi_ortusu"] = df_work["arazi_ortusu"].apply(clean_arazi_ortusu)

    num_cols, cat_cols = get_feature_columns(df_work)
    features = num_cols + cat_cols
    X = df_work[features].copy()
    y = df_work["unit_tl_m2"].values

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", SimpleImputer(strategy="median"), num_cols),
            (
                "cat",
                Pipeline(
                    [
                        ("imp", SimpleImputer(strategy="most_frequent")),
                        ("ohe", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                cat_cols,
            ),
        ]
    )

    base_pipe = Pipeline(
        [
            ("prep", preprocessor),
            (
                "model",
                RandomForestRegressor(
                    n_estimators=200, max_features=0.5, random_state=42, n_jobs=1
                ),
            ),
        ]
    )
    pipe = TransformedTargetRegressor(
        regressor=base_pipe, func=np.log1p, inverse_func=np.expm1
    )

    kf = KFold(n_splits=5, shuffle=True, random_state=42)
    oof_preds = cross_val_predict(pipe, X, y, cv=kf)
    r2 = float(r2_score(y, oof_preds))
    rmse = float(root_mean_squared_error(y, oof_preds))

    pipe.fit(X, y)

    defaults = {}
    for c in num_cols:
        val = df_work[c].median()
        defaults[c] = float(val) if pd.notna(val) else 0.0
    for c in cat_cols:
        defaults[c] = (
            str(df_work[c].mode().iloc[0]) if not df_work[c].mode().empty else "konut"
        )

    median_y = float(np.median(y))
    return {
        "model": pipe,
        "features": features,
        "num_cols": num_cols,
        "cat_cols": cat_cols,
        "defaults": defaults,
        "r2": r2,
        "rmse": rmse,
        "version": version,
        "trained_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "median_price": median_y,
        "index_ref_price": median_y,
        "n_rows": int(len(df_work)),
        "model_name": "Random Forest (Yeniden Eğitildi)",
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
        state = train_model(df, version="v1.0")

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
