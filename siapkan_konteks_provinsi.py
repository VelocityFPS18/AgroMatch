import pandas as pd, numpy as np, re
from pathlib import Path
OUT = Path(r"C:\Users\RASHIFADLI ANANDA\AgroMatch_Final")
D = pd.read_parquet(OUT / "produksi_bps_cleaned.parquet")
F = pd.read_parquet(OUT / "crops_cleaned.parquet")[["Item", "Year", "Area_ha"]]
dr = pd.read_csv(OUT / "drainase_provinsi_T.csv")

def norm(x):
    x = re.sub(r"\bdaerah istimewa\b|\bdki\b|\bdi\b|[^a-z ]", " ", str(x).lower())
    return re.sub(r"\s+", " ", x.replace("kepulauan", "kep")).strip()
D["kunci"] = D["wilayah"].map(norm)
semua_prov = sorted({norm(n) for n in dr["Nama_Provinsi"]})

# satuan luas sawit dan kelapa: ribu bila rasio nasional terhadap FAOSTAT 0,0007-0,0015 (hanya mengisi yang masih kosong)
for kom, item in [("Kelapa Sawit", "Oil palm fruit"), ("Kelapa", "Coconuts, in shell")]:
    m = (D.komoditas == kom) & (D.ukuran == "luas_tanaman")
    n = D[m & (D.tingkat == "nasional")].groupby("tahun")["nilai_asli"].sum()
    med = (n / F[F.Item == item].set_index("Year")["Area_ha"]).dropna().median()
    ok = pd.notna(med) and 0.0007 <= med <= 0.0015
    print(f"{kom} luas: rasio median ke FAOSTAT {med:.5f} -> {'dikonversi x1000' if ok else 'TIDAK dikonversi'}")
    if ok:
        kosong = m & D["nilai_dasar"].isna()
        D.loc[kosong, "nilai_dasar"] = D.loc[kosong, "nilai_asli"] * 1000

TOT = " (total kopi)"
PETA = {"Padi": (["Padi"], "luas_panen", "ha luas panen"), "Jagung": (["Jagung"], "luas_panen", "ha luas panen"),
        "Singkong": (["Singkong"], "luas_panen", "ha luas panen"),
        "Kelapa sawit": (["Kelapa Sawit"], "luas_tanaman", "ha luas tanam"), "Kelapa": (["Kelapa"], "luas_tanaman", "ha luas tanam"),
        "Karet": (["Karet"], "luas_tanaman", "ha luas tanam"), "Kakao": (["Kakao"], "luas_tanaman", "ha luas tanam"),
        "Kopi robusta": (["Kopi"], "luas_tanaman", "ha luas tanam" + TOT), "Kopi arabika": (["Kopi"], "luas_tanaman", "ha luas tanam" + TOT),
        "Teh": (["Teh"], "luas_tanaman", "ha luas tanam"), "Tebu": (["Tebu"], "luas_tanaman", "ha luas tanam"),
        "Pisang": (["Pisang"], "produksi", "ton produksi"), "Kentang": (["Kentang"], "produksi", "ton produksi"),
        "Kubis": (["Kubis"], "produksi", "ton produksi"), "Tomat": (["Tomat"], "produksi", "ton produksi"),
        "Cabai": (["Cabai Besar", "Cabai Rawit"], "produksi", "ton produksi (cabai besar + rawit)"), "Nanas": (["Nenas"], "produksi", "ton produksi")}
hasil = []
for t, (koms, uk, sat) in PETA.items():
    d = D[D.komoditas.isin(koms) & (D.ukuran == uk) & D.nilai_dasar.notna()]
    prov = d[d.tingkat == "provinsi"]
    th = prov.groupby("tahun")["kunci"].nunique(); th = th[th >= 10]
    if th.empty: print("TIDAK ADA data provinsi:", t); continue
    tahun = int(th.index.max())
    p = prov[prov.tahun == tahun].groupby("kunci")["nilai_dasar"].sum()
    nas = d[(d.tingkat == "nasional") & (d.tahun == tahun)]["nilai_dasar"].sum()
    nas = nas if nas > 0 else p.sum()
    peringkat = p.rank(ascending=False, method="min")
    for k in semua_prov:
        v = p.get(k, np.nan)
        hasil.append(dict(tanaman=t, kunci=k, ktx_status="tercatat" if pd.notna(v) else "tidak_tercatat", ktx_satuan=sat, ktx_tahun=tahun,
                          ktx_nilai=v, ktx_nasional=nas, ktx_persen=v / nas * 100 if pd.notna(v) else np.nan,
                          ktx_peringkat=peringkat.get(k, np.nan)))
K = pd.DataFrame(hasil)
K.to_csv(OUT / "konteks_provinsi.csv", index=False, encoding="utf-8-sig")
print("\nTersimpan: konteks_provinsi.csv", K.shape, "| tanaman:", K.tanaman.nunique(), "(cengkeh tidak ada data)")
print(K[K.ktx_peringkat <= 2].sort_values(["tanaman", "ktx_peringkat"])[["tanaman", "kunci", "ktx_tahun", "ktx_nilai", "ktx_persen", "ktx_peringkat"]].to_string(index=False))
