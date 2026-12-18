from pathlib import Path
import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parents[2]
REGRESSION_CSV = ROOT_DIR / "data" / "processed" / "regression_dataset.csv"
VALUE_POINTS_CSV = ROOT_DIR / "data" / "processed" / "value_points.csv"
GRID_PARQUET = ROOT_DIR / "data" / "processed" / "grid_predictions.parquet"
GRID_CSV = ROOT_DIR / "data" / "processed" / "grid_predictions.csv"

SENSITIVE_COLS = {"url", "URL", "ilan_no", "İlan No", "ilan_no_raw"}


def map_imar_grup(val) -> str:
    s = str(val).strip().lower()
    if s in ("bag_bahce", "konut", "sanayi", "tarla", "ticari"):
        return s
    if "ticari" in s:
        return "ticari"
    if "sanayi" in s:
        return "sanayi"
    if "bağ" in s or "bag" in s or "bahçe" in s or "bahce" in s:
        return "bag_bahce"
    if "konut" in s or "villa" in s:
        return "konut"
    return "tarla"


def clean_arazi_ortusu(val) -> str:
    if pd.isna(val):
        return "40"
    try:
        return str(int(float(val)))
    except Exception:
        return str(val).strip()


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

    for col in ["latitude", "longitude", "m2", "fiyat", "unit_tl_m2", "kaks", "gabari"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    if "unit_tl_m2" not in df.columns and {"fiyat", "m2"}.issubset(df.columns):
        df["unit_tl_m2"] = df["fiyat"] / df["m2"]

    if "imar_durumu" in df.columns:
        df["imar_durumu"] = (
            df["imar_durumu"].fillna("tarla").astype(str).str.strip().str.lower()
        )

    if "imar_grup" in df.columns:
        df["imar_grup"] = df["imar_grup"].apply(map_imar_grup)
    elif "imar_durumu" in df.columns:
        df["imar_grup"] = df["imar_durumu"].apply(map_imar_grup)
    else:
        df["imar_grup"] = "tarla"

    if "imar_durumu" not in df.columns:
        df["imar_durumu"] = df["imar_grup"]

    if "tapu_durumu" in df.columns:
        df["tapu_durumu"] = (
            df["tapu_durumu"].fillna("müstakil").astype(str).str.strip().str.lower()
        )

    if "arazi_ortusu" in df.columns:
        df["arazi_ortusu"] = df["arazi_ortusu"].apply(clean_arazi_ortusu)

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
