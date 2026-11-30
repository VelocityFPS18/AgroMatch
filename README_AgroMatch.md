# AgroMatch: Test Run (DRAF)

STATUS: test run. Rentang kebutuhan tumbuh 18 tanaman ditulis dari ingatan umum agronomi
dan BELUM diverifikasi ke FAO EcoCrop atau pedoman BBSDLP. Hasil bukan kesimpulan final.

## File utama (C:\Users\WIN10\AgroMatch_Final)
- climate_cleaned.parquet, cleaning_report.csv : iklim 612 grid, 2016-2025
- crops_cleaned.parquet / _long / .csv, crops_cleaning_report.csv : FAOSTAT Crops, 60 komoditas
- fert_cleaned.parquet / _long / .csv, fert_cleaning_report.csv : FAOSTAT Fertilizers
- grid_profile.parquet : profil 612 grid + elevasi
- crop_requirements_draft.csv : rentang kebutuhan tumbuh (DRAF)
- grid_crop_scores_v2.parquet : skor 0-1 per grid x tanaman
- agromatch_suitability.parquet / .csv : kelas kesesuaian (hasil akhir)

## Metode singkat
Trapesium suhu + faktor air (batas bawah hujan, bulan kering) -> rata-rata geometrik
berbobot (0,6/0,4), elevasi sebagai gerbang. Kelas: >=0,8 Sangat sesuai, 0,5-0,8 Sesuai,
>0-0,5 Marginal, 0 Tidak sesuai (ambang = asumsi).

## Batasan
1. Rentang kebutuhan tumbuh belum diverifikasi (hasil tomat/jagung/cabai kemungkinan terlalu longgar).
2. Tanah (pH, NPK) tidak dihitung.
3. Resolusi grid sekitar 50 km, relief lokal tidak tertangkap.
4. Tidak ada validasi terhadap data produksi per lokasi. FAOSTAT hanya konteks nasional.
5. Kaggle Crop Recommendation dibangkitkan seragam dalam rentang, tidak dipakai.
6. Data pupuk 2023-2024 diduga carry-forward.
7. Hujan ekstrem Papua tengah (>8.000 mm/th, 13 grid) belum bisa dipastikan nyata.
8. Bobot dan ambang kelas adalah asumsi.

## Koreksi path
FAOSTAT dan Kaggle: C:\Users\WIN10\Agromatch\Dataset\...
Nama file Kaggle: Crop_recommendation.csv
