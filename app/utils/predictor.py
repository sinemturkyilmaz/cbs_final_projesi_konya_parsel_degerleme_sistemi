import json
from datetime import datetime
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import streamlit as st
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import r2_score, root_mean_squared_error
from sklearn.model_selection import KFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

ROOT_DIR = Path(__file__).resolve().parents[2]
MODEL_PATH = ROOT_DIR / "models" / "best_model.joblib"
META_PATH = ROOT_DIR / "models" / "model_metadata.json"

EXCLUDED_COLS = {
    "fiyat",
    "unit_tl_m2",
    "ilan_tarihi",
    "toplama_tarihi",
    "kimden",
    "x",
    "y",
}


def get_feature_columns(df: pd.DataFrame) -> tuple[list[str], list[str]]:
    cat_cols = [c for c in ["imar_durumu", "tapu_durumu"] if c in df.columns]
    num_cols = [
        c
        for c in df.columns
        if c not in EXCLUDED_COLS
        and c not in cat_cols
        and pd.api.types.is_numeric_dtype(df[c])
    ]
    return num_cols, cat_cols


def train_model(df: pd.DataFrame, version: str = "v1.0") -> dict:
    num_cols, cat_cols = get_feature_columns(df)
    features = num_cols + cat_cols
    X = df[features].copy()
    y = df["unit_tl_m2"].values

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

    pipe = Pipeline(
        [
            ("prep", preprocessor),
            (
                "model",
                RandomForestRegressor(n_estimators=150, random_state=42, n_jobs=-1),
            ),
        ]
    )

    kf = KFold(n_splits=5, shuffle=True, random_state=42)
    oof_preds = cross_val_predict(pipe, X, y, cv=kf)
    r2 = float(r2_score(y, oof_preds))
    rmse = float(root_mean_squared_error(y, oof_preds))

    pipe.fit(X, y)

    defaults = {}
    for c in num_cols:
        val = df[c].median()
        defaults[c] = float(val) if pd.notna(val) else 0.0
    for c in cat_cols:
        defaults[c] = str(df[c].mode().iloc[0]) if not df[c].mode().empty else "konut"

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
        "median_price": float(np.median(y)),
        "n_rows": int(len(df)),
        "model_name": "RandomForest (Yerel)",
    }


def get_model_state(df: pd.DataFrame) -> dict:
    if "model_state" in st.session_state:
        return st.session_state["model_state"]

    if MODEL_PATH.exists() and META_PATH.exists():
        pipe = joblib.load(MODEL_PATH)
        meta = json.loads(META_PATH.read_text(encoding="utf-8"))
        num_cols, cat_cols = get_feature_columns(df)
        defaults = {c: float(df[c].median()) for c in num_cols if c in df.columns}
        defaults.update(
            {c: str(df[c].mode().iloc[0]) for c in cat_cols if c in df.columns}
        )
        state = {
            "model": pipe,
            "features": meta.get("feature_columns", num_cols + cat_cols),
            "num_cols": num_cols,
            "cat_cols": cat_cols,
            "defaults": defaults,
            "r2": float(meta.get("r2", 0.0)),
            "rmse": float(meta.get("rmse", 0.0)),
            "version": meta.get("version", "v1.0"),
            "trained_at": meta.get("trained_at", "-"),
            "median_price": float(
                meta.get("median_unit_price", df["unit_tl_m2"].median())
            ),
            "n_rows": int(len(df)),
            "model_name": meta.get("model_name", "Eğitilmiş Model"),
        }
    else:
        state = train_model(df, version="v1.0")

    st.session_state["model_state"] = state
    st.session_state["active_df"] = df.copy()
    return state


def predict_point(model_state: dict, input_values: dict) -> tuple[float, float]:
    row = dict(model_state["defaults"])
    row.update(input_values)
    X_new = pd.DataFrame([{col: row.get(col) for col in model_state["features"]}])
    pred_tl_m2 = float(max(model_state["model"].predict(X_new)[0], 1.0))
    price_index = (pred_tl_m2 / model_state["median_price"]) * 100.0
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
