import os
import numpy as np
import geopandas as gpd
import matplotlib.pyplot as plt
from libpysal.weights import KNN
from esda.moran import Moran, Moran_Local

os.makedirs("outputs", exist_ok=True)
np.random.seed(42)

gdf = gpd.read_file("data/processed/value_points.gpkg").to_crs(32636)
y = np.log(gdf["unit_tl_m2"].values)  # fiyat çarpık olduğu için log

# En yakın 8 komşu ağırlık matrisi
w = KNN.from_dataframe(gdf, k=8)
w.transform = "r"

# Global Moran's I
mi = Moran(y, w, permutations=999)
sonuc = f"Global Moran's I = {mi.I:.3f}, z = {mi.z_sim:.2f}, p = {mi.p_sim:.3f} (k=8 KNN, log birim fiyat, 999 permütasyon)"
print(sonuc)
open("outputs/moran_sonuc.txt", "w", encoding="utf-8").write(sonuc)

# LISA
lisa = Moran_Local(y, w, permutations=999, seed=42)
etiket = {1: "HH (yüksek-yüksek)", 2: "LH (düşük-yüksek)", 3: "LL (düşük-düşük)", 4: "HL (yüksek-düşük)"}
gdf["lisa_p"] = lisa.p_sim
gdf["lisa_kume"] = [etiket[q] if p < 0.05 else "Anlamsız" for q, p in zip(lisa.q, lisa.p_sim)]
print(gdf["lisa_kume"].value_counts())

gdf[["point_id", "unit_tl_m2", "lisa_kume", "lisa_p", "geometry"]].to_crs(4326).to_file(
    "data/processed/lisa.gpkg", driver="GPKG")

# Harita
renk = {"HH (yüksek-yüksek)": "#d7191c", "LL (düşük-düşük)": "#2c7bb6",
        "HL (yüksek-düşük)": "#fdae61", "LH (düşük-yüksek)": "#abd9e9", "Anlamsız": "#d9d9d9"}
fig, ax = plt.subplots(figsize=(10, 8))
for k, r in renk.items():
    sec = gdf[gdf["lisa_kume"] == k]
    if len(sec):
        sec.plot(ax=ax, color=r, markersize=25, edgecolor="black", linewidth=0.3, label=f"{k} ({len(sec)})")
ax.set_title("LISA kümeleri – log birim fiyat (p < 0,05)")
ax.legend(loc="lower left")
ax.set_axis_off()
plt.savefig("outputs/lisa_harita.png", dpi=200, bbox_inches="tight")
print("Harita: outputs/lisa_harita.png")