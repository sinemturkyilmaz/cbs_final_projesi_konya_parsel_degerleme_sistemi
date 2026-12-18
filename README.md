# Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi — Konya

Karabük Üniversitesi, Bilgisayar Mühendisliği — BSM419 Final Projesi (2026)
Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab

Bu proje, Konya'daki 300 arsa ilanından elde edilen birim fiyatları (TL/m²) uzaktan algılama (Google Earth Engine) ve OpenStreetMap yakınlık öznitelikleriyle birleştirir. Ardından makine öğrenmesi modelleriyle bölge genelinde arsa değer yüzeyi üretir ve sonuçları bir Streamlit karar destek uygulamasında sunar.

> ⚠️ Bu uygulamanın sonuçları akademik amaçlıdır ve **resmî ekspertiz değildir**.

## Ekip

| Üye | Sorumluluk |
|---|---|
| Sinem Türkyılmaz | Veri toplama, temizleme, OSM öznitelikleri, Moran's I / LISA, veri birleştirme, dokümantasyon |
| Beyza Nur Eker | Veri toplama, GEE öznitelikleri, makine öğrenmesi modelleri, grid tahmini |
| Ayşe Beyza Kulaç | Veri toplama, Streamlit karar destek uygulaması |

## Uygulama ve DOI

- Streamlit uygulaması: _(yayınlanınca eklenecek)_
- Zenodo DOI: _(GitHub Release sonrası eklenecek)_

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
  05_birlestir.py       Tüm öznitelikleri tek veri setinde birleştirir
data/processed/         value_points, osm_features, gee_features, lisa, regression_dataset
data/rasters/           100 m GEE rasterları (EPSG:32636)
models/                 Eğitilmiş en iyi model ve metadata
outputs/                Harita ve analiz çıktıları
app/                    Streamlit uygulaması
data_dictionary.md      Veri sözlüğü
```

`data/raw/` (ham Excel, OSM zip) ve `data/private/` (ilan no ve URL'ler) gizlilik nedeniyle depoda yoktur.

## Kurulum ve çalıştırma

Python 3.10+ gerekir.

```bash
pip install -r requirements.txt
```

Veri hazırlama hattı (ham veriler `data/raw/` altında olmalıdır):

```bash
python notebooks/01_temizleme.py
python notebooks/02_osm.py
python notebooks/03_moran_lisa.py
python notebooks/05_birlestir.py
```

`04_gee_features.js`, Google Earth Engine Code Editor'da çalıştırılır.

Uygulama:

```bash
streamlit run app/app.py
```

## Yöntem özeti

1. **Veri toplama ve kalite kontrolü:** Mükerrer ilanlar, koordinat aralığı, birim fiyat formülü, tarih ve kategori tutarlılığı kontrol edildi. Hatalı koordinatlar (ör. göl içinde kalan nokta, birbirine çok yakın mükerrer parseller) düzeltildi; kaldırılan ilanların yerine yenileri girildi.
2. **Öznitelikler:** 7 OSM mesafesi ve 10 GEE özniteliği (100 m ızgara, 250 m komşuluk ortalaması).
3. **Mekânsal otokorelasyon:** log birim fiyat üzerinde Global Moran's I = **0,542** (z = 21,47, p = 0,001; k = 8 KNN, 999 permütasyon).
   LISA: HH 80, LL 63, HL 14, LH 6, anlamsız 137 nokta. Güçlü kümelenme, modellerde **mekânsal blok çapraz doğrulama** kullanılmasını gerekli kılar.
4. **Modelleme:** Random Forest, XGBoost ve LightGBM; mekânsal blok CV ile R² ve RMSE, SHAP ile öznitelik önemi.
5. **Değer yüzeyi:** En iyi modelle 100 m ızgarada fiyat endeksi tahmini.
6. **Karar destek uygulaması:** Harita, makul fiyat kontrolü (±%15), arama/filtreleme, senaryo analizi.

## Lisans

Kod ve türetilmiş veriler akademik kullanım içindir.
