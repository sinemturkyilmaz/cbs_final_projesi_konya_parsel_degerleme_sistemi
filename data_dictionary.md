# Veri Sözlüğü

Ana model veri seti: `data/processed/regression_dataset.csv` (300 ilan, `05_birlestir.py` ile üretilir).
Birleştirme anahtarı: `point_id`.
Koordinat sistemleri: `latitude`/`longitude` için EPSG:4326 (WGS84), `x`/`y` ve tüm mesafeler için EPSG:32636 (UTM 36N).

> **Gizlilik:** İlan numarası, ilan URL'si, satıcı adı ve telefon numarası veri setinde **yoktur**.
> Yönergede `regression_dataset.csv` için `ilan_no` sütunu istenmektedir. Ancak yönerge ilan no ve URL'nin GitHub'da yayımlanmamasını da şart koştuğu için
> bu sütunun yerine `point_id` kullanılmıştır. İlan no ↔ URL ↔ point_id eşleştirmesi yalnızca raporun gizli ekinde verilir.

## 1. Kimlik ve konum

| Sütun | Açıklama | Tür / Birim | Kaynak |
|---|---|---|---|
| point_id | Benzersiz nokta kimliği (Excel satır no − 1) | tamsayı | Ekip |
| latitude | Enlem | derece (EPSG:4326) | İlan konumu, elle doğrulandı |
| longitude | Boylam | derece (EPSG:4326) | İlan konumu, elle doğrulandı |
| x | Doğu koordinatı | m (EPSG:32636) | `01_temizleme.py` |
| y | Kuzey koordinatı | m (EPSG:32636) | `01_temizleme.py` |

## 2. Hedef değişken

| Sütun | Açıklama | Tür / Birim | Kaynak |
|---|---|---|---|
| unit_tl_m2 | Birim fiyat = fiyat / m² (model log ölçeğinde eğitilir, tahmini TL/m² olarak döndürür) | TL/m² | İlan |

## 3. İlan öznitelikleri

| Sütun | Açıklama | Tür / Değerler | Kaynak |
|---|---|---|---|
| fiyat | İlan fiyatı (modelde kullanılmaz, hedefi sızdırır) | TL | İlan |
| m2 | Parsel alanı | m² | İlan |
| kaks | Kat alanı katsayısı (emsal); 62 ilanda dolu | sayı | İlan |
| gabari | Bina yükseklik sınırı; 21 ilanda dolu | m | İlan |
| imar_durumu | İlandaki ham imar durumu (modelde kullanılmaz) | metin | İlan |
| imar_grup | Gruplanmış imar durumu | kategorik: konut, tarla, bag_bahce, ticari, sanayi | İlan (`01_temizleme.py` ile gruplandı) |
| tapu_durumu | Tapu durumu | kategorik: müstakil, hisseli | İlan |

İmar gruplama kuralı: tarla / arazi / tarla+bağ → `tarla`; konut / villa → `konut`; ticari / ticari+konut → `ticari`; bağ & bahçe → `bag_bahce`; sanayi → `sanayi`.

`value_points.csv` dosyasında ayrıca `ilan_tarihi` ve `toplama_tarihi` sütunları bulunur.
`kaks` ve `gabari` çoğunlukla boştur; model (`05_model.py`) bu boşlukları kendi içinde doldurur.
İlandaki "Kimden" bilgisi modelde kullanılmadığı için yönerge gereği açık dosyalarda yayımlanmaz; yalnızca ekibin gizli dosyasında (`data/private`, depoda yok) tutulur.

## 4. OSM yakınlık öznitelikleri (`02_osm.py`)

Kaynak: Geofabrik Türkiye OSM shapefile'ı (`turkey-261209-free.shp.zip`, 09.12.2026).
Tüm değerler en yakın objeye olan düz (öklid) mesafedir; birim metre, EPSG:32636.

| Sütun | Açıklama | OSM katmanı / filtre |
|---|---|---|
| dist_ana_yol | En yakın ana yola mesafe | gis_osm_roads_free_1: motorway, trunk, primary |
| dist_okul | En yakın okula mesafe | gis_osm_pois_free_1 + pois_a: school |
| dist_hastane | En yakın hastaneye mesafe | gis_osm_pois_free_1 + pois_a: hospital |
| dist_sanayi | En yakın sanayi alanına mesafe | gis_osm_landuse_a_free_1: industrial |
| dist_demiryolu | En yakın demiryoluna mesafe | gis_osm_railways_free_1: rail |
| dist_su | En yakın su yüzeyine (göl, baraj, nehir alanı) mesafe | gis_osm_water_a_free_1 (tümü) |
| dist_park | En yakın park / yeşil alana mesafe | gis_osm_landuse_a_free_1 + pois_a: park |
| dist_durak | En yakın toplu taşıma durağına mesafe (otobüs, tramvay, tren) | gis_osm_transport_free_1: bus_stop, bus_station, tram_stop, railway_station, railway_halt |
| dist_merkez | Konya merkezine (Alaaddin Tepesi, 37.8728 K, 32.4925 D) mesafe | Sabit nokta |

Not: `dist_demiryolu` ile `dist_merkez` arasındaki korelasyon 0,96'dır. SHAP yorumunda bu ikisi birlikte değerlendirilmelidir.

## 5. GEE uzaktan algılama öznitelikleri (`04_gee_features.js`)

Hepsi 100 m ızgarada, EPSG:32636'da hesaplanmıştır. "Çevre" ifadesi 250 m yarıçaplı dairesel komşuluğun ortalaması anlamına gelir.
Ayrıntılar: `data/processed/gee_ozellikler.md`. Rasterlar: `data/rasters/*.tif`.

| Sütun | Açıklama | Birim | GEE koleksiyonu | Tarih | Kaynak çözünürlük |
|---|---|---|---|---|---|
| ndvi | Bitki örtüsü indeksi, 250 m çevre ortalaması | −1 – 1 | COPERNICUS/S2_SR_HARMONIZED + GOOGLE/CLOUD_SCORE_PLUS (cs ≥ 0,6), medyan | 01.06–30.09.2026 | 10 m |
| ndbi | Yapılaşma indeksi (B11, B8), 250 m çevre ortalaması | −1 – 1 | aynı | 01.06–30.09.2026 | 20 m |
| mndwi | Su indeksi (B3, B11), 250 m çevre ortalaması | −1 – 1 | aynı | 01.06–30.09.2026 | 20 m |
| viirs | Gece ışığı, son 12 ay ortalaması, 250 m çevre ortalaması | nW/cm²/sr | NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG | son 12 ay | ~463 m |
| yukseklik | Ortalama yükseklik | m | USGS/SRTMGL1_003 | 2000 | 30 m |
| egim | Ortalama eğim | derece | USGS/SRTMGL1_003 (ee.Terrain.slope) | 2000 | 30 m |
| yapi_payi | Yapılaşmış alan payı (WorldCover 50), 250 m çevre | 0 – 1 | ESA/WorldCover/v200 | 2021 | 10 m |
| tarim_payi | Tarım alanı payı (WorldCover 40), 250 m çevre | 0 – 1 | ESA/WorldCover/v200 | 2021 | 10 m |
| arazi_ortusu | Baskın arazi örtüsü sınıfı (10 ağaç, 20 çalı, 30 çayır, 40 tarım, 50 yapılaşmış, 60 çıplak, 80 su) | kategorik | ESA/WorldCover/v200 | 2021 | 10 m |
| yapi_degisim | Dynamic World "built" olasılığındaki değişim (2025-12/2026-11 − 2017-12/2018-11), 250 m çevre | −1 – 1 | GOOGLE/DYNAMICWORLD/V1 | 2018 → 2026 | 10 m |

Not: `viirs` ile `yapi_payi` arasındaki korelasyon 0,88'dir.

## 6. Diğer çıktı dosyaları

| Dosya | İçerik |
|---|---|
| `data/processed/value_points.csv`, `.geojson` | Temizlenmiş 300 ilan noktası, yalnızca ilan bilgileri (`01_temizleme.py`) |
| `data/processed/value_points.gpkg` | 300 nokta + tüm öznitelikler (ilan, OSM, GEE), EPSG:4326 (`05_birlestir.py`) |
| `data/processed/shp/value_points.shp` | Aynı katmanın shapefile hâli (kısaltılmış sütun adları aşağıda) |
| `data/processed/osm_features.csv` | point_id + 9 OSM mesafesi |
| `data/processed/osm_katmanlar.gpkg` | Mesafe hesabında kullanılan OSM katmanları |
| `data/processed/gee_features.csv` | point_id + 10 GEE özniteliği |
| `data/processed/grid_ozellikleri.parquet` | 200 m aralıklı 147.222 hücrenin konum öznitelikleri; uygulamada yeniden eğitimden sonra haritayı güncellemek için (`07_uygulama_izgara.py`) |
| `data/processed/lisa.gpkg` | point_id, unit_tl_m2, `lisa_kume` (HH, LL, HL, LH, Anlamsız; p < 0,05), `lisa_p` (999 permütasyon) |
| `outputs/moran_sonuc.txt` | Global Moran's I sonucu |
| `outputs/lisa_harita.png` | LISA küme haritası |
| `outputs/model_karsilastirma.csv` | RF / XGBoost / LightGBM: mekânsal blok CV ve rastgele CV ile R², RMSE, MAE |
| `outputs/hiperparametre_sonuclari.csv` | Hiperparametre arama sonuçları |
| `outputs/shap_onem.csv`, `shap_onem.png`, `shap_ozet.png` | SHAP öznitelik önemleri |
| `outputs/cv_bloklari.png`, `gercek_tahmin.png` | CV blokları ve gerçek–tahmin grafiği |
| `models/best_model.joblib`, `model_metadata.json` | En iyi model (Random Forest) ve metadata |
| `data/processed/grid_predictions.parquet` | 100 m ızgara tahminleri (latitude, longitude, tahmin_tl_m2, price_index) |
| `outputs/arazi_degeri_tl_m2_100m.tif`, `fiyat_endeksi_100m.tif` | Değer yüzeyi rasterları; endeks = tahmin / 1355,9 TL/m² × 100 (500 m² müstakil konut referans parselin medyanı) |

## 7. Shapefile sütun adı kısaltmaları

Shapefile sütun adları en fazla 10 karakter olabildiği için `value_points.shp` dosyasında şu kısaltmalar kullanılmıştır:

| Tam ad | Shapefile adı |
|---|---|
| ilan_tarihi | ilan_tarih |
| toplama_tarihi | toplama_tr |
| imar_durumu | imar_durum |
| tapu_durumu | tapu_durum |
| dist_ana_yol | d_ana_yol |
| dist_okul | d_okul |
| dist_hastane | d_hastane |
| dist_sanayi | d_sanayi |
| dist_demiryolu | d_demiryol |
| dist_su | d_su |
| dist_park | d_park |
| dist_durak | d_durak |
| dist_merkez | d_merkez |
| arazi_ortusu | arazi_ort |
| yapi_degisim | yapi_degis |
