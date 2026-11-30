import pandas as pd, numpy as np, shutil
from pathlib import Path
pd.set_option("display.width", 200); pd.set_option("display.float_format", lambda x: f"{x:,.1f}")
OUT = Path(r"C:\Users\RASHIFADLI ANANDA\AgroMatch_Final")
gp = pd.read_parquet(OUT / "grid_profile.parquet").set_index("grid_id")
E = pd.read_csv(OUT / "Elevasi_Indonesia.csv")
fin = pd.read_parquet(OUT / "agromatch_final.parquet")
bk = pd.read_csv(OUT / "crop_bulan_kering.csv").set_index("tanaman")
kr = OUT / "crop_requirements_final.csv"
if not kr.exists():
    shutil.copy(OUT / "crop_requirements_ecocrop.csv", kr)
    print("Dibuat crop_requirements_final.csv. Ubah angka elevasi/suhu/hujan di file ini bila ada sumber baru, lalu jalankan ulang sel ini.")
req = pd.read_csv(kr).set_index("tanaman")

def trap(x, a, b, c, d):
    x = np.asarray(x, float)
    up = np.where(b > a, (x - a) / max(b - a, 1e-9), 1.0); dn = np.where(d > c, (d - x) / max(d - c, 1e-9), 1.0)
    return np.where((x < a) | (x > d), 0.0, np.clip(np.minimum(np.minimum(up, dn), 1.0), 0, 1))

# ---- titik elevasi -> grid terdekat (maks 0,35 derajat) ----
glon, glat, gid = gp["longitude"].to_numpy(), gp["latitude"].to_numpy(), gp.index.to_numpy()
lon, lat = E["longitude"].to_numpy(), E["latitude"].to_numpy(); idx = np.zeros(len(E), int); jr = np.zeros(len(E))
for i in range(0, len(E), 2000):
    dx = (lon[i:i + 2000, None] - glon[None, :]) * np.cos(np.radians(lat[i:i + 2000, None]))
    d = np.sqrt(dx ** 2 + (lat[i:i + 2000, None] - glat[None, :]) ** 2)
    j = d.argmin(axis=1); idx[i:i + 2000] = j; jr[i:i + 2000] = d[np.arange(len(j)), j]
E = E[jr <= 0.35].assign(grid_id=gid[idx[jr <= 0.35]])
E["elev"] = E["elevasi_m"].clip(lower=0)
E = E.join(gp[["elevation_m", "temp_mean"]], on="grid_id")
slope = np.polyfit(gp["elevation_m"] / 1000, gp["temp_mean"], 1)[0]            # C per km, dari data kita sendiri
E["temp_est"] = E["temp_mean"] + slope / 1000 * (E["elev"] - E["elevation_m"])
print(f"Titik dipakai: {len(E)} | gradien suhu: {slope:.2f} C/km | median titik per grid: {E.groupby('grid_id').size().median():.0f}")

# ---- skor: medan (elevasi+suhu per titik, ditambah titik pusat) x air (bulan kering dan hujan) ----
LANTAI = 0.1
S, BC, KA = {}, {}, {}
for k, r in req.iterrows():
    gate = lambda e: ((e >= r.e_abs_min) & (e <= r.e_abs_max)).astype(float)
    v = trap(E["temp_est"], r.t_abs_min, r.t_opt_min, r.t_opt_max, r.t_abs_max) * gate(E["elev"].to_numpy())
    vc = trap(gp["temp_mean"], r.t_abs_min, r.t_opt_min, r.t_opt_max, r.t_abs_max) * gate(gp["elevation_m"].to_numpy())
    g = pd.DataFrame({"v": v, "ok": v > 0, "g": E["grid_id"].to_numpy()}).groupby("g").agg(s=("v", "sum"), k=("ok", "sum"), n=("v", "size")).reindex(gp.index).fillna(0)
    medan = (g["s"].to_numpy() + vc) / (g["n"].to_numpy() + 1)
    bagian = (g["k"].to_numpy() + (vc > 0)) / (g["n"].to_numpy() + 1)
    sl = np.clip((gp["rain_tahun_mean"].to_numpy() - r.r_abs_min) / max(r.r_opt_min - r.r_abs_min, 1e-9), 0, 1)
    do, da = bk.at[k, "kering_opt_maks"], bk.at[k, "kering_abs_maks"]
    sd = np.clip((da - gp["bulan_kering_per_tahun"].to_numpy()) / max(da - do, 1e-9), 0, 1)
    air = np.minimum(sl, sd); sw = np.maximum(air, LANTAI)
    geo = np.exp(0.6 * np.log(np.clip(medan, 1e-9, 1)) + 0.4 * np.log(sw))
    S[k] = np.where(medan <= 0, 0.0, geo); BC[k] = bagian; KA[k] = (air == 0) & (medan > 0)
S, BC, KA = (pd.DataFrame(m, index=gp.index) for m in (S, BC, KA))
K = pd.DataFrame(np.select([S >= .8, S >= .5, S > 0], ["Sangat sesuai", "Sesuai", "Marginal"], "Tidak sesuai"), index=S.index, columns=S.columns)

lm = lambda m, n: m.reset_index().melt(id_vars="grid_id", var_name="tanaman", value_name=n)
baru = (fin.drop(columns=[c for c in ["skor", "kelas", "kendala_air", "bagian_sel_cocok"] if c in fin])
           .merge(lm(S, "skor"), on=["grid_id", "tanaman"]).merge(lm(K, "kelas"), on=["grid_id", "tanaman"])
           .merge(lm(KA, "kendala_air"), on=["grid_id", "tanaman"]).merge(lm(BC, "bagian_sel_cocok"), on=["grid_id", "tanaman"]))
baru["status_hasil"] = "DRAF: elevasi/suhu dari titik dalam sel; batas elevasi minimum dan bulan kering belum terverifikasi"

lama = fin.pivot(index="grid_id", columns="tanaman", values="kelas")
print("\nKelas lama:\n", fin["kelas"].value_counts().to_string()); print("\nKelas baru:\n", baru["kelas"].value_counts().to_string())
lk = lama[K.columns].reindex(K.index)
print("\nGrid bukan 'Tidak sesuai': lama -> baru")
print(pd.DataFrame({"lama": (lk != "Tidak sesuai").sum(), "baru": (K != "Tidak sesuai").sum()}).assign(selisih=lambda d: d.baru - d.lama).sort_values("selisih", ascending=False).to_string())
baru.to_parquet(OUT / "agromatch_final_baru.parquet", index=False); baru.to_csv(OUT / "agromatch_final_baru.csv", index=False, encoding="utf-8-sig")
print("\nTersimpan: agromatch_final_baru.parquet", baru.shape)
