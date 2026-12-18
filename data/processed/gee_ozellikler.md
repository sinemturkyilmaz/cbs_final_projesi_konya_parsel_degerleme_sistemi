# GEE uzaktan algılama öznitelikleri

`notebooks/04_gee_features.js` ile Google Earth Engine'de üretildi.
Tüm öznitelikler EPSG:32636 (UTM 36N) projeksiyonunda, 100 m ızgarada hesaplandı.
Nokta değerleri (`data/processed/gee_features.csv`) ile rasterlar (`data/rasters/<sütun adı>.tif`, her öznitelik
ayrı bir dosya, toplam 10 dosya) aynı görüntüden ve aynı ızgaradan örneklendiği için birbiriyle tutarlıdır.
GEE'den tek çok bantlı dosya (`gee_features_100m.tif`, 129 MB) olarak indirildi; GitHub'ın 100 MB dosya sınırı
nedeniyle değerler değiştirilmeden (kayıpsız sıkıştırmayla) bant bant ayrı dosyalara bölündü.
Koordinatı sonradan düzeltilen ilanların değerleri `notebooks/04c_gee_guncelle.py` ile aynı rasterlardan okunur;
`notebooks/04b_gee_kontrol.py` CSV ile rasterların tutarlılığını kontrol eder.
"Çevre ortalaması" olan öznitelikler, her hücrenin 250 m yarıçaplı dairesel komşuluğunun ortalamasıdır.

| Sütun | Açıklama | Birim | Kaynak (GEE koleksiyonu) | Tarih | Kaynak çözünürlük |
|---|---|---|---|---|---|
| ndvi | Normalize fark bitki örtüsü indeksi, 250 m çevre ortalaması | -1 – 1 | COPERNICUS/S2_SR_HARMONIZED + GOOGLE/CLOUD_SCORE_PLUS (cs ≥ 0,6), medyan kompozit | 01.06.2026 – 30.09.2026 | 10 m |
| ndbi | Normalize fark yapılaşma indeksi, 250 m çevre ortalaması | -1 – 1 | aynı (B11, B8) | 01.06.2026 – 30.09.2026 | 20 m |
| mndwi | Değiştirilmiş normalize fark su indeksi, 250 m çevre ortalaması | -1 – 1 | aynı (B3, B11) | 01.06.2026 – 30.09.2026 | 20 m |
| viirs | Gece ışık yoğunluğu, son 12 aylık ortalama, 250 m çevre ortalaması | nW/cm²/sr | NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG (avg_rad) | Ekim 2025 – Eylül 2026 (12 ay) | ~463 m |
| yukseklik | Ortalama yükseklik | m | USGS/SRTMGL1_003 | 2000 | 30 m |
| egim | Ortalama eğim | derece | USGS/SRTMGL1_003 → ee.Terrain.slope | 2000 | 30 m |
| yapi_payi | Yapılaşmış alan payı (WorldCover sınıf 50), 250 m çevre | 0 – 1 | ESA/WorldCover/v200 | 2021 | 10 m |
| tarim_payi | Tarım alanı payı (WorldCover sınıf 40), 250 m çevre | 0 – 1 | ESA/WorldCover/v200 | 2021 | 10 m |
| arazi_ortusu | Baskın arazi örtüsü sınıfı (kategorik: 10 ağaç, 20 çalı, 30 çayır, 40 tarım, 50 yapılaşmış, 60 çıplak, 80 su) | sınıf | ESA/WorldCover/v200 | 2021 | 10 m |
| yapi_degisim | Yapılaşma değişimi: Dynamic World "built" olasılığı (2025-12/2026-11 ortalaması − 2017-12/2018-11 ortalaması), 250 m çevre | -1 – 1 | GOOGLE/DYNAMICWORLD/V1 | 2018 → 2026 | 10 m |

**Sentinel-2 RGB görüntüsü:** COPERNICUS/S2_SR_HARMONIZED (Sentinel-2 L2A), bantlar B4-B3-B2 (gerçek renk), 30 m.
Görüntü tarihi: **16.10.2026 – 16.12.2026** arasındaki 190 görüntünün bulutsuz (Cloud Score+ cs ≥ 0,6) medyan kompoziti.
Tek bir günün görüntüsü çalışma alanının tamamını kaplamadığı için kompozit kullanıldı.
Görsel: `outputs/sentinel2_rgb.jpg` (ilan noktalarıyla birlikte). Öznitelik katmanlarının önizlemesi: `outputs/gee_oznitelik_katmanlari.png`.
