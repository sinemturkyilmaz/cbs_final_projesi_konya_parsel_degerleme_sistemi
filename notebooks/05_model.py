"""05_model.py - Arsa birim fiyatı (TL/m²) için model geliştirme, eğitim ve test.

Çalıştır (repo kökünden):  python notebooks/05_model.py

Girdi : data/processed/value_points.csv, osm_features.csv, gee_features.csv (point_id ile birleşir)
Çıktı : models/best_model.joblib, models/model_metadata.json
        outputs/model_karsilastirma.csv, outputs/hiperparametre_sonuclari.csv
        outputs/shap_ozet.png, outputs/shap_onem.png, outputs/gercek_tahmin.png, outputs/cv_bloklari.png

Yöntem
- Hedef: unit_tl_m2. Fiyat dağılımı çok çarpık olduğu için modeller log(TL/m²) üzerinde eğitilir,
  tahminler TL/m²'ye geri çevrilir (TransformedTargetRegressor). R², RMSE ve MAE TL/m² ölçeğinde raporlanır.
- Değerlendirme: mekânsal blok çapraz doğrulama. Çalışma alanı 5 km x 5 km bloklara bölünür, aynı
  bloktaki ilanlar hep aynı katmanda kalır (GroupKFold, 5 katman). Böylece model komşu ilanları
  "ezberleyerek" iyi görünemez. Karşılaştırma için rastgele 5 katmanlı CV sonucu da verilir.
- Hiperparametre ayarı: her model için bir parametre ızgarası, yine mekânsal blok CV ile (en düşük RMSE).
- En iyi model tüm veriyle yeniden eğitilir ve SHAP (TreeExplainer) ile açıklanır.
"""
import json
import warnings
from datetime import datetime
from pathlib import Path

import joblib
import lightgbm as lgb
import matplotlib
import numpy as np
import pandas as pd
import shap
import sklearn
import xgboost as xgb
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import GridSearchCV, GroupKFold, KFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
OUT, MODELS = ROOT / "outputs", ROOT / "models"
OUT.mkdir(exist_ok=True)
MODELS.mkdir(exist_ok=True)
SEED = 42
BLOK_M = 5000

# Modelden çıkarılacak ilanlar. (point_id 42'nin koordinatı Beyşehir Gölü'ne düşüyordu; 18.12.2026'da
# düzeltildi ve GEE öznitelikleri 04c_gee_guncelle.py ile güncellendi, artık tüm ilanlar kullanılıyor.)
HARIC = []

ILAN = ["m2", "kaks", "gabari"]
# OSM uzaklıkları osm_features.csv'deki tüm dist_* sütunlarıdır (02_osm.py ne üretirse o).
OSM = [c for c in pd.read_csv(ROOT / "data/processed/osm_features.csv", nrows=0).columns if c.startswith("dist_")]
GEE = ["ndvi", "ndbi", "mndwi", "viirs", "yukseklik", "egim", "yapi_payi", "tarim_payi", "yapi_degisim"]
NUM = ILAN + OSM + GEE
CAT = ["imar_grup", "tapu_durumu", "arazi_ortusu"]
FEATURES = NUM + CAT

# ---------------------------------------------------------------- 1) Veri
d = (pd.read_csv(ROOT / "data/processed/value_points.csv")
     .merge(pd.read_csv(ROOT / "data/processed/osm_features.csv"), on="point_id", validate="1:1")
     .merge(pd.read_csv(ROOT / "data/processed/gee_features.csv"), on="point_id", validate="1:1"))
d = d[~d["point_id"].isin(HARIC)].reset_index(drop=True)
d["arazi_ortusu"] = d["arazi_ortusu"].round().astype(int).astype(str)
assert d[OSM + GEE + ["m2", "unit_tl_m2"]].notna().all().all()
X, y = d[FEATURES], d["unit_tl_m2"].values
d["blok"] = (d["x"] // BLOK_M).astype(int).astype(str) + "_" + (d["y"] // BLOK_M).astype(int).astype(str)
groups = d["blok"].values
print(f"{len(d)} ilan, {len(FEATURES)} öznitelik, {d['blok'].nunique()} mekânsal blok")

cv_blok = GroupKFold(n_splits=5, shuffle=True, random_state=SEED)
cv_rast = KFold(n_splits=5, shuffle=True, random_state=SEED)


def pipe(model):
    prep = ColumnTransformer([
        ("num", SimpleImputer(strategy="median", add_indicator=True), NUM),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CAT),
    ], verbose_feature_names_out=False)
    reg = Pipeline([("prep", prep), ("model", model)])
    return TransformedTargetRegressor(regressor=reg, func=np.log, inverse_func=np.exp)


MODELLER = {
    "Random Forest": (
        RandomForestRegressor(random_state=SEED, n_jobs=-1),
        {"regressor__model__n_estimators": [300, 600],
         "regressor__model__max_depth": [None, 12],
         "regressor__model__min_samples_leaf": [1, 3],
         "regressor__model__max_features": [1.0, 0.5]}),
    "XGBoost": (
        xgb.XGBRegressor(random_state=SEED, n_jobs=2, verbosity=0),
        {"regressor__model__n_estimators": [300, 600],
         "regressor__model__learning_rate": [0.03, 0.08],
         "regressor__model__max_depth": [3, 5],
         "regressor__model__subsample": [0.8],
         "regressor__model__colsample_bytree": [0.7, 1.0]}),
    "LightGBM": (
        lgb.LGBMRegressor(random_state=SEED, n_jobs=2, verbose=-1),
        {"regressor__model__n_estimators": [300, 600],
         "regressor__model__learning_rate": [0.03, 0.08],
         "regressor__model__num_leaves": [8, 16],
         "regressor__model__min_child_samples": [5, 15],
         "regressor__model__colsample_bytree": [0.7]}),
}


def skorla(model, cv, grp=None):
    p = cross_val_predict(model, X, y, cv=cv, groups=grp)
    return p, {"R2": r2_score(y, p), "RMSE": root_mean_squared_error(y, p), "MAE": mean_absolute_error(y, p)}


# ---------------------------------------------------------------- 2) Eğitim, ayar, karşılaştırma
satirlar, tum_ayar, en_iyi = [], [], None
for ad, (model, grid) in MODELLER.items():
    _, varsayilan = skorla(pipe(model), cv_blok, groups)
    gs = GridSearchCV(pipe(model), grid, cv=cv_blok, scoring="neg_root_mean_squared_error", n_jobs=1)
    gs.fit(X, y, groups=groups)
    r = pd.DataFrame(gs.cv_results_)[["params", "mean_test_score", "std_test_score"]]
    r["model"], r["RMSE_TL_m2"] = ad, -r["mean_test_score"]
    tum_ayar.append(r[["model", "params", "RMSE_TL_m2", "std_test_score"]])
    ayarli = pipe(model).set_params(**gs.best_params_)
    p_blok, blok = skorla(ayarli, cv_blok, groups)
    _, rast = skorla(ayarli, cv_rast)
    satirlar.append({
        "Model": ad,
        "En iyi parametreler": {k.split("__")[-1]: v for k, v in gs.best_params_.items()},
        "R2 varsayılan (blok CV)": varsayilan["R2"], "RMSE varsayılan (blok CV)": varsayilan["RMSE"],
        "R2 (blok CV)": blok["R2"], "RMSE (blok CV)": blok["RMSE"], "MAE (blok CV)": blok["MAE"],
        "R2 (rastgele CV)": rast["R2"], "RMSE (rastgele CV)": rast["RMSE"],
    })
    print(f"{ad:14s} blok CV  R²={blok['R2']:.3f}  RMSE={blok['RMSE']:,.0f} TL/m²  (varsayılan R²={varsayilan['R2']:.3f}) "
          f"| rastgele CV R²={rast['R2']:.3f}")
    if en_iyi is None or blok["RMSE"] < en_iyi[2]["RMSE"]:
        en_iyi = (ad, ayarli, blok, p_blok)

tablo = pd.DataFrame(satirlar)
tablo.to_csv(OUT / "model_karsilastirma.csv", index=False, encoding="utf-8-sig")
pd.concat(tum_ayar).to_csv(OUT / "hiperparametre_sonuclari.csv", index=False, encoding="utf-8-sig")

ad, model, blok, p_blok = en_iyi
print(f"\nEn iyi model: {ad}")

# ---------------------------------------------------------------- 3) Tüm veriyle eğit ve kaydet
model.fit(X, y)
joblib.dump(model, MODELS / "best_model.joblib", compress=3)
meta = {
    "model_name": ad,
    "version": "v1.0",
    "trained_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    "n_rows": int(len(d)),
    "excluded_point_ids": HARIC,
    "target": "unit_tl_m2 (TL/m², model log ölçeğinde eğitildi, tahmin TL/m² döner)",
    "feature_columns": FEATURES,
    "numeric_columns": NUM,
    "categorical_columns": CAT,
    "categories": {c: sorted(d[c].astype(str).unique().tolist()) for c in CAT},
    "cv": f"Mekânsal blok CV: {BLOK_M // 1000} km bloklar, GroupKFold(5)",
    "r2": round(blok["R2"], 4),
    "rmse": round(blok["RMSE"], 1),
    "mae": round(blok["MAE"], 1),
    "median_unit_price": float(np.median(y)),
    "best_params": {k.split("__")[-1]: v for k, v in model.get_params().items()
                    if k.startswith("regressor__model__") and k.split("__")[-1] in
                    {p.split("__")[-1] for p in MODELLER[ad][1]}},
    "library_versions": {"scikit-learn": sklearn.__version__, "xgboost": xgb.__version__,
                         "lightgbm": lgb.__version__, "numpy": np.__version__, "pandas": pd.__version__},
}
(MODELS / "model_metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

# ---------------------------------------------------------------- 4) Grafikler
reg = model.regressor_
Xt = pd.DataFrame(reg.named_steps["prep"].transform(X), columns=reg.named_steps["prep"].get_feature_names_out())
sv = shap.TreeExplainer(reg.named_steps["model"]).shap_values(Xt)
plt.figure()
shap.summary_plot(sv, Xt, show=False, max_display=15)
plt.title(f"SHAP - {ad} (log TL/m² üzerindeki etki)")
plt.savefig(OUT / "shap_ozet.png", dpi=150, bbox_inches="tight")
plt.close("all")
plt.figure()
shap.summary_plot(sv, Xt, plot_type="bar", show=False, max_display=15)
plt.title(f"Öznitelik önemi (ortalama |SHAP|) - {ad}")
plt.savefig(OUT / "shap_onem.png", dpi=150, bbox_inches="tight")
plt.close("all")
onem = pd.Series(np.abs(sv).mean(0), index=Xt.columns).sort_values(ascending=False)
onem.round(4).to_csv(OUT / "shap_onem.csv", header=["ortalama_abs_shap"], encoding="utf-8-sig")

fig, ax = plt.subplots(figsize=(6, 6))
ax.scatter(y, p_blok, s=14, alpha=0.6)
lim = [min(y.min(), p_blok.min()), max(y.max(), p_blok.max())]
ax.plot(lim, lim, "k--", lw=1)
ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xlabel("Gerçek birim fiyat (TL/m²)"); ax.set_ylabel("Tahmin (TL/m², mekânsal blok CV)")
ax.set_title(f"{ad}: R² = {blok['R2']:.3f}, RMSE = {blok['RMSE']:,.0f} TL/m²")
fig.savefig(OUT / "gercek_tahmin.png", dpi=150, bbox_inches="tight")

fig, ax = plt.subplots(figsize=(8, 6))
kod = pd.factorize(d["blok"])[0]
ax.scatter(d["x"], d["y"], c=kod % 20, cmap="tab20", s=12)
ax.set_title(f"Mekânsal CV blokları ({BLOK_M // 1000} km, {d['blok'].nunique()} blok)")
ax.set_xlabel("x (UTM 36N, m)"); ax.set_ylabel("y (m)"); ax.set_aspect("equal")
fig.savefig(OUT / "cv_bloklari.png", dpi=150, bbox_inches="tight")

print("\nKarşılaştırma tablosu:")
print(tablo[["Model", "R2 (blok CV)", "RMSE (blok CV)", "MAE (blok CV)", "R2 (rastgele CV)"]].round(3).to_string(index=False))
print("\nEn önemli 10 öznitelik (SHAP):")
print(onem.head(10).round(4).to_string())
