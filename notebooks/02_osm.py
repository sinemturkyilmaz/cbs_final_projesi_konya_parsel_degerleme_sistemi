import geopandas as gpd
from shapely.geometry import Point

ZIP = "data/raw/turkey-261209-free.shp.zip"

pts = gpd.read_file("data/processed/value_points.gpkg")
minx, miny, maxx, maxy = pts.total_bounds
bbox = (minx - 0.05, miny - 0.05, maxx + 0.05, maxy + 0.05)

def oku(katman, where=None):
    print(f"{katman} okunuyor...")
    return gpd.read_file(f"zip://{ZIP}!{katman}.shp", bbox=bbox, where=where)

katmanlar = {
    "dist_ana_yol":   [("gis_osm_roads_free_1", "fclass IN ('motorway','trunk','primary')")],
    "dist_okul":      [("gis_osm_pois_free_1", "fclass = 'school'"),
                       ("gis_osm_pois_a_free_1", "fclass = 'school'")],
    "dist_hastane":   [("gis_osm_pois_free_1", "fclass = 'hospital'"),
                       ("gis_osm_pois_a_free_1", "fclass = 'hospital'")],
    "dist_sanayi":    [("gis_osm_landuse_a_free_1", "fclass = 'industrial'")],
    "dist_demiryolu": [("gis_osm_railways_free_1", "fclass = 'rail'")],
    "dist_su":        [("gis_osm_water_a_free_1", None)],
    "dist_park":      [("gis_osm_landuse_a_free_1", "fclass = 'park'"),
                       ("gis_osm_pois_a_free_1", "fclass = 'park'")],
    "dist_durak":     [("gis_osm_transport_free_1",
                        "fclass IN ('bus_stop','bus_station','tram_stop','railway_station','railway_halt')")],
}

out = pts.to_crs(32636)[["point_id", "geometry"]].copy()

for ad, kaynaklar in katmanlar.items():
    parcalar = [oku(k, w) for k, w in kaynaklar]
    f = gpd.pd.concat(parcalar, ignore_index=True)[["geometry"]]
    f = gpd.GeoDataFrame(f, crs=parcalar[0].crs).to_crs(32636)

    j = gpd.sjoin_nearest(out[["point_id", "geometry"]], f, distance_col=ad)
    out[ad] = j.groupby("point_id")[ad].min().reindex(out["point_id"]).values

    f.to_file("data/processed/osm_katmanlar.gpkg", layer=ad, driver="GPKG")
    print(f"  {ad}: {len(f)} obje, ortalama uzaklık {out[ad].mean():.0f} m")

# Şehir merkezi: Alaaddin Tepesi
merkez = gpd.GeoSeries([Point(32.4925, 37.8728)], crs=4326).to_crs(32636).iloc[0]
out["dist_merkez"] = out.geometry.distance(merkez)

out.drop(columns="geometry").round(1).to_csv("data/processed/osm_features.csv", index=False)
print("\nBitti. Özet (metre):")
print(out.drop(columns=["geometry", "point_id"]).describe().round(0))