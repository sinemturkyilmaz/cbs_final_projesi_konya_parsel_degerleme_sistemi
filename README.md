# Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi — Konya

**Ders:** BSM419 / CME434 Coğrafi Bilgi Sistemleri — Karabük Üniversitesi, Bilgisayar Mühendisliği Bölümü (Final Projesi, 2026)
**Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab**

Bu proje, Konya'daki 300 arsa ilanından elde edilen birim fiyatları (TL/m²) uzaktan algılama (Google Earth Engine) ve OpenStreetMap yakınlık öznitelikleriyle birleştirir. Ardından makine öğrenmesi modelleriyle bölge genelinde arsa değer yüzeyi üretir ve sonuçları bir Streamlit karar destek uygulamasında sunar.

> ⚠️ Bu uygulamanın sonuçları akademik amaçlıdır ve **resmî ekspertiz değildir**.

## Ekip

| Üye | Öğrenci No | Sorumluluk |
|---|---|---|
| Sinem Türkyılmaz | 2210205017 | Veri toplama, temizleme, OSM öznitelikleri, Moran's I / LISA, veri birleştirme, dokümantasyon |
| Beyza Nur Eker | 2210205034 | Veri toplama, GEE öznitelikleri, makine öğrenmesi modelleri, grid tahmini |
| Ayşe Beyza Kulaç | 2210205025 | Veri toplama, Streamlit karar destek uygulaması |

## Uygulama ve DOI

- **Streamlit uygulaması:** https://cbsfinalprojesikonyaparseldegerlemesistemi-zpawx6ytugneah2od3h.streamlit.app/
- Zenodo DOI: [![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25449571.svg)](https://doi.org/10.5281/zenodo.25449571)

## Veri

- **İlanlar:** Kamuya açık emlak ilanlarından elle toplanan 300 arsa ilanı (Selçuklu, Meram, Karatay ve çevre ilçeler; ilan tarihleri 27.11.2026–17.12.2026).
  Otomatik veri kazıma (bot/scraper) kullanılmadı. Satıcı adı, telefon numarası, ilan no ve URL **paylaşılmaz**; ilan no ↔ point_id eşleştirmesi yalnızca raporun gizli ekindedir.
- **OSM:** Geofabrik Türkiye shapefile'ı (09.12.2026).
- **Uzaktan algılama:** Sentinel-2 SR, VIIRS, SRTM, ESA WorldCover, Dynamic World (Google Earth Engine).

Tüm sütunların açıklaması [`data_dictionary.md`](data_dictionary.md) dosyasındadır.

## Klasör yapısı

```
notebooks/
  01_temizleme.py       Excel → temiz ilan noktaları (value_points)
  02_osm.py             OSM yakınlık mesafeleri (Geofabrik)
  03_moran_lisa.py      Global Moran's I ve LISA kümeleri
  04_gee_features.js    GEE öznitelikleri ve rasterlar (Earth Engine Code Editor)
  04b_gee_kontrol.py    GEE çıktı kontrolü
  04c_gee_guncelle.py   Koordinatı düzeltilen noktaların GEE değerlerini rasterlardan günceller
  05_birlestir.py       Tüm öznitelikleri tek veri setinde birleştirir (regression_dataset.csv)
  05_model.py           RF / XGBoost / LightGBM, hiperparametre arama, mekânsal blok CV, SHAP
  06_grid_tahmin.py     100 m ızgarada değer ve fiyat endeksi tahmini
  07_uygulama_izgara.py  Uygulamada yeniden eğitim sonrası harita güncellemesi için ızgara öznitelikleri
data/processed/         value_points (csv/gpkg/geojson, shp/), osm_features, gee_features, lisa,
                        regression_dataset, grid_predictions, grid_ozellikleri
data/rasters/           100 m GEE rasterları (EPSG:32636)
models/                 Eğitilmiş en iyi model ve metadata
outputs/                Harita ve analiz çıktıları
app/                    Streamlit uygulaması
data_dictionary.md      Veri sözlüğü
```

`data/raw/` (ham Excel, OSM zip) ve `data/private/` (ilan no ve URL'ler) gizlilik nedeniyle depoda yoktur.

## Kurulum ve çalıştırma

Python 3.12+ gerekir.

```bash
pip install -r requirements.txt
```

Veri hazırlama hattı (ham veriler `data/raw/` altında olmalıdır):

```bash
python notebooks/01_temizleme.py
python notebooks/02_osm.py
python notebooks/03_moran_lisa.py
python notebooks/05_birlestir.py
python notebooks/05_model.py
python notebooks/06_grid_tahmin.py
python notebooks/07_uygulama_izgara.py
```

`04_gee_features.js`, Google Earth Engine Code Editor'da çalıştırılır.

Uygulama:

```bash
streamlit run app/app.py
```

## Yöntem özeti

1. **Veri toplama ve kalite kontrolü:** Mükerrer ilanlar, koordinat aralığı, birim fiyat formülü, tarih ve kategori tutarlılığı kontrol edildi. Hatalı koordinatlar (ör. göl içinde kalan nokta, birbirine çok yakın mükerrer parseller) düzeltildi; kaldırılan ilanların yerine yenileri girildi.
2. **Öznitelikler:** 9 OSM mesafesi (ana yol, okul, hastane, sanayi, demiryolu, su, park, toplu taşıma durağı, merkez) ve 10 GEE özniteliği (100 m ızgara, 250 m komşuluk ortalaması).
3. **Mekânsal otokorelasyon:** log birim fiyat üzerinde Global Moran's I = **0,542** (z = 21,47, p = 0,001; k = 8 KNN, 999 permütasyon).
   LISA: HH 80, LL 63, HL 14, LH 6, anlamsız 137 nokta. Güçlü kümelenme, modellerde **mekânsal blok çapraz doğrulama** kullanılmasını gerekli kılar.
4. **Modelleme:** Random Forest, XGBoost ve LightGBM, log birim fiyat üzerinde; hiperparametre araması ve mekânsal blok CV (5 km bloklar, GroupKFold 5).

   | Model | R² (blok CV) | RMSE (TL/m²) | MAE (TL/m²) |
   |---|---|---|---|
   | **Random Forest** | **0,673** | **2464** | 1220 |
   | XGBoost | 0,666 | 2490 | 1185 |
   | LightGBM | 0,630 | 2621 | 1266 |

   SHAP'e göre en etkili öznitelikler: gece ışığı (viirs), imar grubu (tarla/konut), parsel alanı, parka uzaklık, merkeze ve hastaneye uzaklık.
5. **Değer yüzeyi:** En iyi model (Random Forest) ile 100 m ızgarada TL/m² ve fiyat endeksi (çalışma alanı medyanı = 100) haritaları.
6. **Karar destek uygulaması:** Harita, makul fiyat kontrolü (±%15), arama/filtreleme, senaryo analizi.

## Lisans

Kod ve türetilmiş veriler akademik kullanım içindir.
