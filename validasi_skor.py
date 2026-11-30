import pandas as pd, numpy as np, re
from pathlib import Path
pd.set_option("display.width", 220); pd.set_option("display.float_format", lambda x: f"{x:,.2f}")
OUT = Path(r"C:\Users\RASHIFADLI ANANDA\AgroMatch_Final")
def norm(x):
    x = re.sub(r"\bdaerah istimewa\b|\bdki\b|\bdi\b|[^a-z ]", " ", str(x).lower()); return re.sub(r"\s+", " ", x.replace("kepulauan", "kep")).strip()
V = pd.read_csv(OUT / "validasi_provinsi_detail.csv")[["tanaman", "kunci", "bobot"]]
def ukur(nama_file):
    S = pd.read_parquet(OUT / nama_file)[["grid_id", "tanaman", "skor", "kelas", "provinsi"]]
    S["kunci"] = S["provinsi"].map(norm); S["ok"] = S["kelas"].ne("Tidak sesuai")
    g = S.groupby(["tanaman", "kunci"]).agg(frac_ok=("ok", "mean"), skor=("skor", "mean")).reset_index()
    j = V.merge(g, on=["tanaman", "kunci"], how="inner")
    return j.groupby("tanaman").apply(lambda d: pd.Series({
        "frac_ok": (d.bobot * d.frac_ok).sum() / d.bobot.sum(), "skor": (d.bobot * d.skor).sum() / d.bobot.sum(),
        "bobot_prov_ok<50%": d.loc[d.frac_ok < 0.5, "bobot"].sum() / d.bobot.sum() * 100,
        "bobot_tanpa_grid_ok": d.loc[d.frac_ok == 0, "bobot"].sum() / d.bobot.sum() * 100}))
L, B = ukur("agromatch_final.parquet"), ukur("agromatch_final_baru.parquet")
R = L.join(B, lsuffix="_lama", rsuffix="_baru")
print("Validasi BPS: provinsi sentra (berbobot luas/produksi). frac_ok = bagian grid yang bukan 'Tidak sesuai'")
print(R[["frac_ok_lama", "frac_ok_baru", "skor_lama", "skor_baru", "bobot_prov_ok<50%_lama", "bobot_prov_ok<50%_baru", "bobot_tanpa_grid_ok_baru"]].to_string())
R.to_csv(OUT / "validasi_skor_lama_vs_baru.csv", encoding="utf-8-sig")
