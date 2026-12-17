from pathlib import Path
import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parents[2]
REGRESSION_CSV = ROOT_DIR / "data" / "processed" / "regression_dataset.csv"
VALUE_POINTS_CSV = ROOT_DIR / "data" / "processed" / "value_points.csv"
GRID_PARQUET = ROOT_DIR / "data" / "processed" / "grid_predictions.parquet"
GRID_CSV = ROOT_DIR / "data" / "processed" / "grid_predictions.csv"

SENSITIVE_COLS = {"url", "URL", "ilan_no", "İlan No", "ilan_no_raw"}


@st.cache_data
def load_listings() -> pd.DataFrame:
    path = REGRESSION_CSV if REGRESSION_CSV.exists() else VALUE_POINTS_CSV
    if not path.exists():
        st.error(f"Veri dosyası bulunamadı: {path}")
        st.stop()

    df = pd.read_csv(path)
    df = df.drop(
        columns=[c for c in df.columns if c in SENSITIVE_COLS], errors="ignore"
    )

    num_cols = ["latitude", "longitude", "m2", "fiyat", "unit_tl_m2", "kaks", "gabari"]
    for col in num_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    if "unit_tl_m2" not in df.columns and {"fiyat", "m2"}.issubset(df.columns):
        df["unit_tl_m2"] = df["fiyat"] / df["m2"]

    for col in ["imar_durumu", "tapu_durumu", "kimden"]:
        if col in df.columns:
            df[col] = (
                df[col].fillna("belirtilmemiş").astype(str).str.strip().str.lower()
            )

    df = df.dropna(subset=["latitude", "longitude", "unit_tl_m2", "m2"]).reset_index(
        drop=True
    )
    return df


@st.cache_data
def load_grid() -> pd.DataFrame | None:
    if GRID_PARQUET.exists():
        return pd.read_parquet(GRID_PARQUET)
    if GRID_CSV.exists():
        return pd.read_csv(GRID_CSV)
    return None
