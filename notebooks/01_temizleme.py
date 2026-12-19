import pandas as pd
import geopandas as gpd

# 1) Oku ve boşlukları temizle
df = pd.read_excel("data/raw/Book.xlsx", dtype=str)
df.columns = df.columns.str.strip()
df = df.apply(lambda s: s.str.strip())
df = df.dropna(subset=["ilan_no"])

# 2) Sayı ve tarih sütunları
for c in ["m2", "fiyat", "kaks", "gabari", "latitude", "longitude"]:
    df[c] = pd.to_numeric(df[c].str.replace(",", "."), errors="coerce")
for c in ["ilan_tarihi", "toplama_tarihi"]:
    df[c] = pd.to_datetime(df[c]).dt.date

# 3) Birim fiyatı yeniden hesapla (Excel formülüne güvenmiyoruz)
df["unit_tl_m2"] = df["fiyat"] / df["m2"]

# 4) İmar gruplaması (Excel'deki ham değer aynen kalıyor)
imar_map = {
    "tarla": "tarla", "arazi": "tarla", "tarla+bağ": "tarla",
    "konut": "konut", "villa": "konut",
    "ticari": "ticari", "ticari+konut": "ticari",
    "bağ&bahçe": "bag_bahce", "sanayi": "sanayi",
}
df["imar_grup"] = df["imar_durumu"].str.lower().str.replace(" ", "").map(imar_map)

# 5) Kontroller: hata varsa burada durur
assert df["ilan_no"].is_unique, "Tekrar eden ilan var"
assert df[["m2", "fiyat", "latitude", "longitude"]].notna().all().all(), "Boş sayı var"
assert df["imar_grup"].notna().all(), df.loc[df["imar_grup"].isna(), "imar_durumu"].unique()
assert df["latitude"].between(37, 38.6).all() and df["longitude"].between(31.2, 33.6).all()

# 6) Gizli kimlik yerine sıra numarası
df = df.reset_index(drop=True)
df.insert(0, "point_id", range(1, len(df) + 1))

# 7) Özel dosya (URL ve ilan no burada kalıyor, GitHub'a gitmez)
df.to_csv("data/private/ilanlar_tam.csv", index=False, encoding="utf-8-sig")

# 8) Açık dosyalar: URL, ilan no ve modelde kullanılmayan "kimden" YOK
#    (yönerge: yalnızca modelin ihtiyaç duyduğu değişkenler yayımlanır)
gdf = gpd.GeoDataFrame(
    df.drop(columns=["ilan_no", "url", "kimden"]),
    geometry=gpd.points_from_xy(df["longitude"], df["latitude"]),
    crs="EPSG:4326",
)
utm = gdf.to_crs("EPSG:32636")  # UTM 36N, metre cinsinden
gdf["x"] = utm.geometry.x.round(1)
gdf["y"] = utm.geometry.y.round(1)

gdf.drop(columns="geometry").to_csv("data/processed/value_points.csv", index=False, encoding="utf-8-sig")
gdf.to_file("data/processed/value_points.gpkg", layer="value_points", driver="GPKG")
gdf.to_file("data/processed/value_points.geojson", driver="GeoJSON")

print(len(gdf), "ilan yazıldı")
print(gdf["imar_grup"].value_counts())
print(gdf["unit_tl_m2"].describe().round(0))