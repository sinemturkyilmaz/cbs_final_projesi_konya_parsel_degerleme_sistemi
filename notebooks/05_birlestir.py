import geopandas as gpd
import pandas as pd

vp  = pd.read_csv("data/processed/value_points.csv", encoding="utf-8-sig")
osm = pd.read_csv("data/processed/osm_features.csv")
gee = pd.read_csv("data/processed/gee_features.csv", encoding="utf-8-sig")

df = vp.merge(osm, on="point_id", how="left").merge(gee, on="point_id", how="left")
assert len(df) == 300, f"Satır sayısı bozuldu: {len(df)}"

kimlik  = ["point_id", "latitude", "longitude", "x", "y"]
hedef   = ["unit_tl_m2"]  # model log ölçeğini kendi içinde alır (05_model.py)
ilan    = ["fiyat", "m2", "kaks", "gabari", "imar_durumu", "imar_grup", "tapu_durumu"]
osm_ozl = ["dist_ana_yol", "dist_okul", "dist_hastane", "dist_sanayi",
           "dist_demiryolu", "dist_su", "dist_park", "dist_durak", "dist_merkez"]
gee_ozl = ["ndvi", "ndbi", "mndwi", "viirs", "yukseklik", "egim",
           "yapi_payi", "tarim_payi", "arazi_ortusu", "yapi_degisim"]

df = df[kimlik + hedef + ilan + osm_ozl + gee_ozl]
eksik = df.isna().sum()
print("Boş değer:", eksik[eksik > 0].to_dict() or "yok", "(kaks/gabari boşlukları beklenen)")
print(f"{len(df)} ilan, {len(df.columns)} sütun")

df.to_csv("data/processed/regression_dataset.csv", index=False, encoding="utf-8-sig")
print("Yazıldı: data/processed/regression_dataset.csv")

# value_points.gpkg ve .shp: tüm öznitelikleri içeren nokta katmanı (EPSG:4326)
tam = vp.merge(osm, on="point_id").merge(gee, on="point_id")
gdf = gpd.GeoDataFrame(tam, geometry=gpd.points_from_xy(tam.longitude, tam.latitude), crs=4326)
gdf.to_file("data/processed/value_points.gpkg", layer="value_points", driver="GPKG")

# Shapefile sütun adları en fazla 10 karakter olabilir
kisa = {"ilan_tarihi": "ilan_tarih", "imar_durumu": "imar_durum", "tapu_durumu": "tapu_durum",
        "toplama_tarihi": "toplama_tr", "dist_ana_yol": "d_ana_yol", "dist_okul": "d_okul",
        "dist_hastane": "d_hastane", "dist_sanayi": "d_sanayi", "dist_demiryolu": "d_demiryol",
        "dist_su": "d_su", "dist_park": "d_park", "dist_durak": "d_durak", "dist_merkez": "d_merkez", "arazi_ortusu": "arazi_ort",
        "yapi_degisim": "yapi_degis"}
assert all(len(kisa.get(c, c)) <= 10 for c in gdf.columns if c != "geometry")
gdf.rename(columns=kisa).to_file("data/processed/shp/value_points.shp", encoding="utf-8")
print(f"Yazıldı: value_points.gpkg ve shp/value_points.shp ({len(gdf.columns) - 1} öznitelik)")
