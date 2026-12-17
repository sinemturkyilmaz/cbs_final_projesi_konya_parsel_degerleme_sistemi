import numpy as np
import pandas as pd

vp  = pd.read_csv("data/processed/value_points.csv", encoding="utf-8-sig")
osm = pd.read_csv("data/processed/osm_features.csv")
gee = pd.read_csv("data/processed/gee_features.csv", encoding="utf-8-sig")

df = vp.merge(osm, on="point_id", how="left").merge(gee, on="point_id", how="left")
assert len(df) == 300, f"Satır sayısı bozuldu: {len(df)}"
df["log_unit_tl_m2"] = np.log(df["unit_tl_m2"])

kimlik  = ["point_id", "latitude", "longitude", "x", "y"]
hedef   = ["unit_tl_m2", "log_unit_tl_m2"]
ilan    = ["m2", "imar_grup", "tapu_durumu", "kimden"]
osm_ozl = ["dist_ana_yol", "dist_okul", "dist_hastane", "dist_sanayi",
           "dist_demiryolu", "dist_su", "dist_merkez"]
gee_ozl = ["ndvi", "ndbi", "mndwi", "viirs", "yukseklik", "egim",
           "yapi_payi", "tarim_payi", "arazi_ortusu", "yapi_degisim"]

df = df[kimlik + hedef + ilan + osm_ozl + gee_ozl]
eksik = df.isna().sum()
print("Boş değer:", eksik[eksik > 0].to_dict() or "yok")
print(f"{len(df)} ilan, {len(ilan + osm_ozl + gee_ozl)} özellik")

df.to_csv("data/processed/regression_dataset.csv", index=False, encoding="utf-8-sig")
print("Yazıldı: data/processed/regression_dataset.csv")