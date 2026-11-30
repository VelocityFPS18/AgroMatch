# AgroMatch

Rentang kebutuhan tumbuh 18 tanaman ditulis dari data Agroklimat (Suhu & Hujan) dan Lahan (Elevasi & Tanah)

## File utama
- climate_cleaned.parquet, cleaning_report.csv : iklim 612 grid, 2016-2025
- crops_cleaned.parquet / _long / .csv, crops_cleaning_report.csv : FAOSTAT Crops, 60 komoditas
- fert_cleaned.parquet / _long / .csv, fert_cleaning_report.csv : FAOSTAT Fertilizers
- grid_profile.parquet : profil 612 grid + elevasi
- crop_requirements_draft.csv : rentang kebutuhan tumbuh 
- grid_crop_scores_v2.parquet : skor 0-1 per grid x tanaman
- agromatch_suitability.parquet / .csv : kelas kesesuaian (hasil akhir)

## Metode Skoring
Trapesium suhu + faktor air (batas bawah hujan, bulan kering) -> rata-rata geometrik
berbobot (0,6/0,4), elevasi sebagai gerbang. Kelas: >=0,8 Sangat sesuai, 0,5-0,8 Sesuai,
>0-0,5 Marginal, 0 Tidak sesuai (ambang = asumsi).

## Cara Jalankan Aplikasi
1. Unduh seluruh file utama atau semua file yang tersedia untuk menghindari kekurangan file saat menjalankan aplikasi.
2. Simpan seluruh file dalam satu folder dengan lokasi penyimpanan yang mudah ditemukan.
3. Buka folder tersebut melalui VS Code atau akses melalui Anaconda Prompt.
4. Masukkan alamat folder AgroMatch pada Anaconda Prompt. Contoh: C:\Users\WIN10\AgroMatch
5. Pastikan seluruh library yang dibutuhkan, seperti Streamlit, Pydeck, dan library lainnya, sudah terinstal.
6. Jalankan aplikasi dengan mengetik perintah berikut: streamlit run app.py
7. Tunggu hingga aplikasi terbuka secara otomatis pada browser.
