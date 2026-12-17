# GEE uzaktan algılama öznitelikleri

`notebooks/04_gee_features.js` ile Google Earth Engine'de üretildi.
Tüm öznitelikler EPSG:32636 (UTM 36N) projeksiyonunda, 100 m ızgarada hesaplandı.
Nokta değerleri (`data/processed/gee_features.csv`) ile raster (`data/rasters/gee_features_100m.tif`)
aynı görüntüden ve aynı ızgaradan örneklendiği için birbiriyle tutarlıdır.
"Çevre ortalaması" olan öznitelikler, her hücrenin 250 m yarıçaplı dairesel komşuluğunun ortalamasıdır.

| Sütun | Açıklama | Birim | Kaynak (GEE koleksiyonu) | Tarih | Kaynak çözünürlük |
|---|---|---|---|---|---|
| ndvi | Normalize fark bitki örtüsü indeksi, 250 m çevre ortalaması | -1 – 1 | COPERNICUS/S2_SR_HARMONIZED + GOOGLE/CLOUD_SCORE_PLUS (cs ≥ 0,6), medyan kompozit | 01.06.2026 – 30.09.2026 | 10 m |
| ndbi | Normalize fark yapılaşma indeksi, 250 m çevre ortalaması | -1 – 1 | aynı (B11, B8) | 01.06.2026 – 30.09.2026 | 20 m |
| mndwi | Değiştirilmiş normalize fark su indeksi, 250 m çevre ortalaması | -1 – 1 | aynı (B3, B11) | 01.06.2026 – 30.09.2026 | 20 m |
| viirs | Gece ışık yoğunluğu, son 12 aylık ortalama, 250 m çevre ortalaması | nW/cm²/sr | NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG (avg_rad) | GEE çıktısındaki "VIIRS ilk ay / son ay" | ~463 m |
| yukseklik | Ortalama yükseklik | m | USGS/SRTMGL1_003 | 2000 | 30 m |
| egim | Ortalama eğim | derece | USGS/SRTMGL1_003 → ee.Terrain.slope | 2000 | 30 m |
| yapi_payi | Yapılaşmış alan payı (WorldCover sınıf 50), 250 m çevre | 0 – 1 | ESA/WorldCover/v200 | 2021 | 10 m |
| tarim_payi | Tarım alanı payı (WorldCover sınıf 40), 250 m çevre | 0 – 1 | ESA/WorldCover/v200 | 2021 | 10 m |
| arazi_ortusu | Baskın arazi örtüsü sınıfı (kategorik: 10 ağaç, 20 çalı, 30 çayır, 40 tarım, 50 yapılaşmış, 60 çıplak, 80 su) | sınıf | ESA/WorldCover/v200 | 2021 | 10 m |
| yapi_degisim | Yapılaşma değişimi: Dynamic World "built" olasılığı (2025-12/2026-11 ortalaması − 2017-12/2018-11 ortalaması), 250 m çevre | -1 – 1 | GOOGLE/DYNAMICWORLD/V1 | 2018 → 2026 | 10 m |

**Sentinel-2 RGB görüntüsü:** `sentinel2_rgb.tif`, Alaaddin Tepesi'ni kapsayan, 01.09.2026 sonrası
bulut oranı %10'un altındaki en güncel Sentinel-2 L2A görüntüsü (B4-B3-B2).
Görüntü tarihi: **____ (GEE konsolundaki "Sentinel-2 RGB görüntü tarihi" satırından yazılacak)**.
