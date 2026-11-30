"""AgroMatch - Kesesuaian Iklim dan Elevasi 18 Tanaman.
Jalankan: streamlit run app26.py
Data utama: agromatch_final.parquet, grid_profile.parquet,
crops_cleaned.parquet.
Data opsional: crop_soil_requirements.csv, crop_requirements_final.csv, crop_bulan_kering.csv,
validasi_skor_lama_vs_baru.csv, konteks_provinsi.csv.
Semua gaya (CSS) dan tema ada di berkas ini; tidak perlu style.css atau config.toml.
"""

import inspect
import re
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import quote

import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

_BASE = Path(__file__).resolve().parent
DATA_DIR = _BASE / "data" if (_BASE / "data").exists() else _BASE

KELAS = ["Sangat sesuai", "Sesuai", "Marginal", "Tidak sesuai"]
LUAS = "Luas panen se-Indonesia 2024 (ha)"
KONTEKS = "Konteks provinsi"

TEKS_PH = {
    "ph_optimum": "pH sesuai",
    "ph_di_bawah_atau_di_atas_optimum": "pH di luar optimum (masih dalam batas)",
    "ph_di_luar_batas": "pH di luar batas, perlu pengapuran"
}

ID_TEKS = {
    "light": "ringan (berpasir)",
    "medium": "sedang (lempung)",
    "heavy": "berat (liat)",
    "organic": "organik (gambut)",
    "wide": "semua tekstur"
}

# Warna dan bentuk kategori (bentuk membantu pembaca buta warna)
HEX_KELAS = {
    "Sangat sesuai": "#1b7a3c",
    "Sesuai": "#8cc96a",
    "Marginal": "#f2c230",
    "Tidak sesuai": "#d64541",
}
# Simbol teks (untuk tabel dan label); versi grafis ada di badge_kelas()
SIMBOL = {"Sangat sesuai": "🌟", "Sesuai": "✅", "Marginal": "⚠️", "Tidak sesuai": "⛔"}
HEX_BADGE = {"Sangat sesuai": "#1b7a3c", "Sesuai": "#5ca53c", "Marginal": "#e0a000", "Tidak sesuai": "#d64541"}
RGB_KELAS = {
    "Sangat sesuai": [27, 122, 60, 215],
    "Sesuai": [140, 201, 106, 215],
    "Marginal": [242, 194, 48, 215],
    "Tidak sesuai": [214, 69, 65, 215],
}

st.set_page_config(page_title="AgroMatch", page_icon="🌱", layout="wide")

# ------------------------------------------------------------
# KOMPATIBILITAS VERSI STREAMLIT
# ------------------------------------------------------------

try:
    _VER = tuple(int(x) for x in re.findall(r"\d+", st.__version__)[:2])
except Exception:
    _VER = (1, 40)

KW_LEBAR = {"width": "stretch"} if _VER >= (1, 50) else {"use_container_width": True}

try:
    ADA_PILIH = "on_select" in inspect.signature(st.pydeck_chart).parameters
except Exception:
    ADA_PILIH = False


def tampil_peta(deck, key, klik=False):
    """Gambar peta. Bila klik=True dan Streamlit mendukung, kembalikan event seleksi."""
    if ADA_PILIH:
        if klik:
            return st.pydeck_chart(deck, key=key, on_select="rerun",
                                   selection_mode="single-object", **KW_LEBAR)
        st.pydeck_chart(deck, key=key, **KW_LEBAR)
        return None
    st.pydeck_chart(deck, **KW_LEBAR)
    return None


def id_klik(ev, layer_id):
    """grid_id dari titik yang diklik pada layer tertentu (atau None)."""
    try:
        objs = ev["selection"]["objects"].get(layer_id) or []
        return str(objs[0]["grid_id"]) if objs else None
    except Exception:
        return None


def tabel(df, cfg=None, tinggi=None):
    """Tabel interaktif (bisa diurutkan dan dicari lewat toolbar tabel)."""
    kw = dict(KW_LEBAR)
    kw["hide_index"] = True
    if cfg:
        kw["column_config"] = cfg
    if tinggi:
        kw["height"] = int(tinggi)
    st.dataframe(df, **kw)


# ------------------------------------------------------------
# GAYA TAMPILAN (semua CSS ada di berkas ini)
# ------------------------------------------------------------

CSS_UTAMA = """
:root{
  --g900:#1f4d2b; --g700:#2f6b3a; --g500:#5a9a62; --sage:#e3ede0;
  --soft:#f3f8f0; --line:#d9e5d4; --ink:#1f2d1f; --mute:#5f7261;
}
.block-container{padding-top:2rem; padding-bottom:3rem; max-width:1280px;}

/* Header */
.hero{display:flex; align-items:center; gap:1.1rem; padding:1.5rem 1.8rem; margin-bottom:1.2rem;
  background:linear-gradient(120deg,#e9f3e4 0%,#f7fbf4 60%,#ffffff 100%);
  border:1px solid var(--line); border-radius:20px; box-shadow:0 2px 14px rgba(47,107,58,.07);}
.hero-ic{width:58px; height:58px; border-radius:16px; background:var(--g700); color:#fff;
  display:flex; align-items:center; justify-content:center; font-size:1.8rem; flex:none;}
.hero h1{margin:0; padding:0; font-size:1.85rem; font-weight:700; color:var(--g900); line-height:1.2;}
.hero p{margin:.3rem 0 0 0; color:var(--mute); font-size:.97rem;}

/* Navigasi tab */
.stTabs [data-baseweb="tab-list"]{gap:.4rem; border-bottom:1px solid var(--line);}
.stTabs [data-baseweb="tab"]{padding:.65rem 1.2rem; border-radius:10px 10px 0 0; font-weight:600;}
.stTabs [aria-selected="true"]{background:var(--sage);}

/* Judul bagian */
.sec{margin:1.4rem 0 .7rem 0;}
.sec h3{margin:0; padding:0; font-size:1.2rem; font-weight:700; color:var(--g900);}
.sec p{margin:.2rem 0 0 0; color:var(--mute); font-size:.9rem;}
.sec-label{font-size:.78rem; font-weight:700; letter-spacing:.06em; text-transform:uppercase; color:var(--g700); margin-bottom:.3rem;}

/* Chip lokasi */
.chip{display:inline-flex; align-items:center; gap:.4rem; padding:.4rem .9rem; margin:.4rem 0 .9rem 0;
  background:var(--sage); color:var(--g900); border-radius:999px; font-weight:600; font-size:.95rem;}
.chip.alt{background:#fff; border:1px solid var(--line); font-weight:500; color:var(--mute); font-size:.85rem; margin-left:.4rem;}

/* Kartu informasi */
.cards{display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:1rem; margin:.3rem 0 .8rem 0;}
.card{background:#fff; border:1px solid var(--line); border-radius:16px; padding:1rem 1.15rem;
  box-shadow:0 1px 8px rgba(47,107,58,.06); border-top:4px solid var(--accent,#5a9a62); min-height:112px;}
.card .lb{display:flex; align-items:center; gap:.45rem; font-size:.82rem; color:var(--mute); font-weight:600;}
.card .ic{width:28px; height:28px; border-radius:8px; background:var(--soft); display:inline-flex; align-items:center; justify-content:center; font-size:1rem;}
.card .nv{margin-top:.55rem; font-size:1.7rem; font-weight:700; color:var(--g900); line-height:1.15;}
.card .nv small{font-size:.85rem; font-weight:500; color:var(--mute); margin-left:.25rem;}

/* Tabel */
.tw{border:1px solid var(--line); border-radius:14px; overflow:auto; max-height:540px; background:#fff;}
.tw table{border-collapse:separate; border-spacing:0; width:100%; font-size:.88rem;}
.tw th{position:sticky; top:0; z-index:1; background:#dcebd6; color:#1f3d27; text-align:left;
  padding:.7rem .9rem; font-weight:700; border-bottom:1px solid #c6dac0; white-space:nowrap;}
.tw td{padding:.65rem .9rem; color:#1f2d1f; border-bottom:1px solid #edf2ea; vertical-align:top; line-height:1.4;}
.tw tbody tr:nth-child(even) td{background:#f6faf3;}
.tw tbody tr:hover td{background:#eaf3e5;}
.tw tbody tr:last-child td{border-bottom:none;}
.tw td.nm{font-weight:600; color:var(--g900); white-space:nowrap;}
.sk{display:flex; align-items:center; gap:.6rem; min-width:150px;}
.sk .bar{flex:1; height:9px; background:#e6eee2; border-radius:999px; overflow:hidden;}
.sk .bar span{display:block; height:100%; border-radius:999px;}
.sk b{font-variant-numeric:tabular-nums; color:var(--g900); min-width:2.4rem; text-align:right;}
.kosong{padding:.9rem 1rem; color:var(--mute); background:var(--soft); border-radius:12px; border:1px dashed var(--line);}

/* Legenda */
.legend{display:flex; flex-wrap:wrap; gap:.6rem 1.2rem; align-items:center; padding:.75rem 1.1rem; margin:.6rem 0 .4rem 0;
  background:#fff; border:1px solid var(--line); border-radius:14px;}
.legend .t{font-weight:700; color:var(--g900); font-size:.88rem; margin-right:.3rem;}
.legend span.i{display:inline-flex; align-items:center; gap:.45rem; color:var(--ink); font-size:.88rem;}
.legend i{display:inline-block; width:14px; height:14px; border-radius:50%; border:2px solid #fff; box-shadow:0 0 0 1px #c9d6c4;}

/* Wadah, expander, peta */
div[data-testid="stExpander"]{border:1px solid var(--line); border-radius:14px; background:#fff; margin-bottom:.6rem;}
div[data-testid="stExpander"] summary{font-weight:600;}
div[data-testid="stVerticalBlockBorderWrapper"]{border-radius:16px;}
div[data-testid="stDeckGlJsonChart"]{border:1px solid var(--line); border-radius:16px; overflow:hidden;}

.foot{margin-top:2rem; padding:.9rem 1.1rem; background:var(--soft); border:1px solid var(--line); border-radius:12px; color:var(--mute); font-size:.85rem;}
/* ===== Light theme cadangan ===== */
:root{color-scheme:light;}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:#f7faf5 !important; color:#1f2d1f !important;}
[data-testid="stHeader"]{background:#f7faf5 !important;}
[data-testid="stHeader"] *,[data-testid="stToolbar"] *{color:#1f2d1f !important;}
[data-testid="stMarkdownContainer"]{color:#1f2d1f;}
[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] *{color:#5f7261 !important;}
[data-testid="stWidgetLabel"],[data-testid="stWidgetLabel"] *{color:#1f2d1f !important;}
[data-testid="stRadio"] label,[data-testid="stRadio"] label *{color:#1f2d1f !important;}
div[data-testid="stVerticalBlockBorderWrapper"]{border-color:#d9e5d4 !important;}

/* Tab */
.stTabs [data-baseweb="tab"] p{color:#1f2d1f !important;}
.stTabs [aria-selected="true"] p{color:#1f4d2b !important;}
.stTabs [data-baseweb="tab-highlight"]{background:#2f6b3a !important;}

/* Selectbox, multiselect, input angka */
div[data-baseweb="select"] > div{background:#ffffff !important; border:1px solid #cbd9c5 !important;}
div[data-baseweb="select"] *{color:#1f2d1f !important;}
div[data-baseweb="select"] svg{fill:#5f7261 !important;}
div[data-baseweb="input"],div[data-baseweb="base-input"]{background:#ffffff !important; border-color:#cbd9c5 !important;}
div[data-baseweb="input"] input,div[data-baseweb="base-input"] input{color:#1f2d1f !important; -webkit-text-fill-color:#1f2d1f !important; background:#ffffff !important;}
[data-testid="stNumberInput"] button{background:#e8f0e4 !important; color:#1f2d1f !important;}
span[data-baseweb="tag"]{background:#dcebd6 !important; border:1px solid #c6dac0 !important;}
span[data-baseweb="tag"] *{color:#1f4d2b !important;}
span[data-baseweb="tag"] svg{fill:#1f4d2b !important;}

/* Daftar dropdown */
div[data-baseweb="popover"],div[data-baseweb="popover"] ul,div[data-baseweb="menu"]{background:#ffffff !important;}
div[data-baseweb="popover"] li,div[data-baseweb="popover"] li *{background:#ffffff !important; color:#1f2d1f !important;}
div[data-baseweb="popover"] li:hover,div[data-baseweb="popover"] li[aria-selected="true"]{background:#e8f0e4 !important;}
div[data-baseweb="popover"] li:hover *,div[data-baseweb="popover"] li[aria-selected="true"] *{background:#e8f0e4 !important;}

/* Expander */
div[data-testid="stExpander"] details,div[data-testid="stExpander"] summary{background:#f3f8f0 !important; color:#1f2d1f !important; border-radius:14px;}
div[data-testid="stExpander"] summary *{color:#1f2d1f !important;}
div[data-testid="stExpander"] summary svg{fill:#1f2d1f !important;}
div[data-testid="stExpander"] details[open] summary{border-bottom-left-radius:0; border-bottom-right-radius:0;}
div[data-testid="stExpander"] [data-testid="stExpanderDetails"]{background:#ffffff !important;}
[data-testid="stDownloadButton"] button{background:#2f6b3a !important; border:1px solid #2f6b3a !important; border-radius:10px !important;}
[data-testid="stDownloadButton"] button *{color:#ffffff !important;}
[data-testid="stDownloadButton"] button:hover{background:#1f4d2b !important;}
/* ===== Teks markdown dan caption dibuat gelap agar terbaca ===== */
[data-testid="stMarkdownContainer"] > p,[data-testid="stMarkdownContainer"] > p *,
[data-testid="stMarkdownContainer"] > ul,[data-testid="stMarkdownContainer"] > ul *,
[data-testid="stMarkdownContainer"] > ol,[data-testid="stMarkdownContainer"] > ol *{color:#1f2d1f !important; opacity:1 !important;}
[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] *{color:#2b3d2c !important; opacity:1 !important;}
.katex,.katex *{color:#1f2d1f !important;}
/* ===== Ringkasan, badge, distribusi, polesan ===== */
@keyframes naik{from{opacity:0; transform:translateY(8px);} to{opacity:1; transform:none;}}
.hero,.card,.tw,.legend,.dist,.sum{animation:naik .45s ease both;}

.sum{display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:1rem; padding:1.1rem 1.3rem; margin:.2rem 0 .6rem 0;
  background:linear-gradient(120deg,#e9f3e4,#ffffff); border:1px solid var(--line); border-radius:16px;}
.sum-t{font-size:.78rem; font-weight:700; color:var(--g700); text-transform:uppercase; letter-spacing:.05em;}
.sum-n{font-size:1.5rem; font-weight:700; color:var(--g900); line-height:1.3;}
.sum-n small{font-size:.9rem; font-weight:500; color:var(--mute);}
.sum-c{display:flex; flex-wrap:wrap; gap:.5rem;}
.sc{display:inline-flex; align-items:center; gap:.4rem; padding:.35rem .8rem; background:#fff; border:1px solid var(--line); border-radius:999px; font-size:.85rem; color:var(--ink);}
.sc i{width:10px; height:10px; border-radius:50%; display:inline-block;}

.bd{display:inline-block; padding:.18rem .6rem; border-radius:999px; font-weight:600; font-size:.78rem; white-space:nowrap;}
.bd.g{background:#dff1dc; color:#1b5e2f;}
.bd.y{background:#fdf1c9; color:#7a5a00;}
.bd.r{background:#fbdcd9; color:#9b2c27;}
.bd.n{background:#eceee9; color:#4a5a4b;}
.bs{margin-top:.25rem; color:#5f7261; font-size:.78rem; line-height:1.35;}

.dist{background:#fff; border:1px solid var(--line); border-radius:16px; padding:1rem 1.1rem; box-shadow:0 1px 8px rgba(47,107,58,.06);}
.dist h4{margin:0; padding:0; font-size:.95rem; font-weight:700; color:var(--g900);}
.dist .tot{color:var(--mute); font-size:.82rem; margin-top:.15rem;}
.stack{display:flex; height:14px; border-radius:999px; overflow:hidden; background:#e6eee2; margin:.7rem 0 .8rem 0;}
.stack span{display:block; height:100%;}
.dr{display:flex; align-items:center; gap:.5rem; padding:.4rem 0; font-size:.88rem; color:var(--ink); border-bottom:1px solid #eef3eb;}
.dr:last-child{border-bottom:none;}
.dr i{width:11px; height:11px; border-radius:50%; display:inline-block; flex:none;}
.dr .n{margin-left:auto; font-variant-numeric:tabular-nums; font-weight:700; color:var(--g900);}
.dr .n small{font-weight:500; color:var(--mute);}

@media (max-width:640px){
  .block-container{padding-left:1rem; padding-right:1rem;}
  .hero{padding:1rem 1.1rem; gap:.8rem;}
  .hero-ic{width:46px; height:46px; font-size:1.4rem;}
  .hero h1{font-size:1.3rem;}
  .card .nv{font-size:1.4rem;}
  .tw{max-height:420px;}
  .sum-n{font-size:1.2rem;}
}
"""

CSS_BARU = """
/* ===== Mini-grafik rentang ===== */
.rg{margin:.6rem 0 .15rem 0;}
.rg .rt{display:flex; justify-content:space-between; align-items:center; gap:.5rem; font-size:.8rem; font-weight:600; color:#1f2d1f;}
.rg .tr{position:relative; height:10px; margin:.4rem 0 .25rem 0;}
.rg .zn{position:absolute; left:0; right:0; top:0; bottom:0; border-radius:999px; overflow:hidden; background:#f6d3d0;}
.rg .zn .ab{position:absolute; top:0; height:100%; background:#fbeaa8;}
.rg .zn .op{position:absolute; top:0; height:100%; background:#8fd18a;}
.rg .mk{position:absolute; top:-4px; width:5px; height:18px; border-radius:3px; background:#1b5e2f; border:1.5px solid #fff; transform:translateX(-50%); box-shadow:0 0 0 1px rgba(0,0,0,.3);}
.rg .mk.y{background:#9a6b00;}
.rg .mk.r{background:#b3261e;}
.rg .ax{display:flex; justify-content:space-between; gap:.5rem; font-size:.7rem; color:#5f7261; line-height:1.3;}
.rg-key{display:flex; flex-wrap:wrap; gap:.3rem 1rem; font-size:.75rem; color:#5f7261; margin:.2rem 0 .6rem 0;}
.rg-key i{display:inline-block; width:22px; height:8px; border-radius:999px; margin-right:.35rem; vertical-align:middle;}

/* ===== Kartu per tanaman (tampilan HP) ===== */
.cc-grid{display:grid; grid-template-columns:repeat(auto-fill,minmax(290px,1fr)); gap:1rem; margin:.4rem 0 1.1rem 0;}
.cc{background:#fff; border:1px solid var(--line); border-top:5px solid var(--accent,#5a9a62); border-radius:16px; padding:1rem 1.1rem; box-shadow:0 1px 8px rgba(47,107,58,.06);}
.cc-h{display:flex; justify-content:space-between; align-items:center; gap:.6rem; margin-bottom:.55rem;}
.cc-n{font-size:1.08rem; font-weight:700; color:var(--g900);}
.cc-f{margin:.6rem 0 .1rem 0; padding:.5rem .75rem; background:var(--soft); border-radius:10px; font-size:.82rem; color:var(--ink); line-height:1.4;}
.cc-f b{color:var(--g900);}
.cc-s{margin:.1rem 0 .5rem 0; padding:.3rem .65rem; background:#fdf1c9; color:#7a5a00; border-radius:8px; font-size:.8rem; font-weight:600;}
.cc-k{margin-top:.6rem; color:var(--mute); font-size:.78rem; line-height:1.4;}

/* ===== Profil iklim, perhatian, legenda gradasi ===== */
.prof{background:#fff; border:1px solid var(--line); border-radius:16px; padding:1rem 1.2rem; margin:.3rem 0 .8rem 0; box-shadow:0 1px 8px rgba(47,107,58,.06);}
.prof .pt{font-size:.78rem; font-weight:700; color:var(--g700); text-transform:uppercase; letter-spacing:.05em;}
.prof .ps{margin:.35rem 0 .7rem 0; color:var(--ink); font-size:.95rem; line-height:1.5;}
.prof .pg{display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:.6rem;}
.prof .pi{background:var(--soft); border-radius:12px; padding:.6rem .8rem;}
.prof .pi small{display:block; color:var(--mute); font-size:.74rem; font-weight:600;}
.prof .pi b{color:var(--g900); font-size:.92rem;}
.warn{background:#fff6e0; border:1px solid #f0d58a; border-left:6px solid #e0a030; border-radius:14px; padding:.8rem 1.1rem; margin:.4rem 0 .8rem 0;}
.warn .wt{font-weight:700; color:#7a5a00; margin-bottom:.25rem;}
.warn ul{margin:0; padding-left:1.2rem; color:#3d3a2a; font-size:.9rem; line-height:1.5;}
.okp{background:#eef7ea; border:1px solid #cfe3c8; border-radius:14px; padding:.65rem 1.1rem; margin:.4rem 0 .8rem 0; color:#1f4d2b; font-size:.9rem;}
.grad{height:10px; width:180px; border-radius:999px; background:linear-gradient(90deg,#d64541,#f2c230,#1b7a3c); display:inline-block; vertical-align:middle;}
.tiga{display:grid; grid-template-columns:repeat(auto-fit,minmax(240px,1fr)); gap:1rem; margin:.4rem 0 1rem 0;}
.tiga .t{background:#fff; border:1px solid var(--line); border-top:4px solid var(--g500); border-radius:14px; padding:.9rem 1.1rem; font-size:.92rem; line-height:1.5; color:var(--ink);}
.tiga .t b{display:block; color:var(--g900); margin-bottom:.25rem;}

/* ===== Tombol unduh: posisi dan huruf diperbaiki ===== */
[data-testid="stDownloadButton"]{margin:.2rem 0 .6rem 0;}
[data-testid="stDownloadButton"] button{min-height:2.7rem; padding:.45rem 1.1rem !important; white-space:nowrap;}
div[data-testid="stHorizontalBlock"]:has(.dlrow){gap:.6rem !important; flex-wrap:wrap !important; justify-content:flex-start !important;}
div[data-testid="stHorizontalBlock"]:has(.dlrow) > div{flex:0 0 auto !important; width:auto !important; min-width:0 !important;}
.dlrow{display:block; height:0;}
[data-testid="stDownloadButton"] button p,
[data-testid="stDownloadButton"] button span,
[data-testid="stDownloadButton"] button div{font-family:inherit !important; font-size:.92rem !important; font-weight:600 !important; letter-spacing:0 !important; color:#ffffff !important; opacity:1 !important; white-space:nowrap;}

/* ===== Tabel interaktif dan sub-tab ===== */
div[data-testid="stDataFrame"]{border:1px solid var(--line); border-radius:14px; overflow:hidden;}

@media (max-width:640px){
  .cc-grid{grid-template-columns:1fr;}
  .prof .pg{grid-template-columns:1fr;}
}
"""

CSS_CETAK = """
body{background:#ffffff; margin:0; font-family:"Segoe UI",Roboto,Arial,sans-serif; color:#1f2d1f;}
.wrap{max-width:980px; margin:0 auto; padding:1.2rem;}
.noprint{margin:0 0 1rem 0;}
.noprint button{background:#2f6b3a; color:#fff; border:0; border-radius:10px; padding:.6rem 1.2rem; font-size:.95rem; font-weight:600; cursor:pointer;}
@page{size:A4; margin:12mm;}
@media print{
  .noprint{display:none !important;}
  .cc{break-inside:avoid;}
  .cc-grid{grid-template-columns:repeat(2,1fr);}
  *{-webkit-print-color-adjust:exact; print-color-adjust:exact;}
}
"""

st.markdown("<style>" + CSS_UTAMA + CSS_BARU + "</style>", unsafe_allow_html=True)


# ------------------------------------------------------------
# LOAD DATA
# ------------------------------------------------------------

@st.cache_data
def muat():
    suit = pd.read_parquet(DATA_DIR / "agromatch_final.parquet")
    grid = pd.read_parquet(DATA_DIR / "grid_profile.parquet")

    luas = pd.read_parquet(
        DATA_DIR / "crops_cleaned.parquet",
        columns=["Item", "Year", "Area_ha"]
    )

    luas = luas[luas["Year"] == 2024].set_index("Item")["Area_ha"]

    # Syarat pH dan tekstur per tanaman (opsional)
    try:
        rq = pd.read_csv(DATA_DIR / "crop_soil_requirements.csv")

        kolom_wajib = [
            "tanaman", "ph_abs_min", "ph_opt_min",
            "ph_opt_max", "ph_abs_max", "tekstur_optimum"
        ]

        rq = rq[kolom_wajib]

        kolom_rq = [c for c in kolom_wajib if c != "tanaman"]

        suit = suit.drop(
            columns=[c for c in kolom_rq if c in suit.columns],
            errors="ignore"
        )

        suit = suit.merge(rq, on="tanaman", how="left")

    except Exception:
        pass

    kolom_grid = ["temp_mean", "rain_tahun_mean", "elevation_m", "bulan_kering_per_tahun"]
    kolom_tambah = [c for c in kolom_grid if c in grid.columns and c not in suit.columns]
    if kolom_tambah:
        suit = suit.merge(grid[["grid_id"] + kolom_tambah], on="grid_id", how="left")

    # Toleransi bulan kering per tanaman (opsional)
    try:
        bk = pd.read_csv(DATA_DIR / "crop_bulan_kering.csv")
        kb = [c for c in ["kering_opt_maks", "kering_abs_maks", "status_bulan_kering"] if c in bk.columns]
        bk = bk[["tanaman"] + kb].drop_duplicates("tanaman")
        suit = suit.drop(columns=kb, errors="ignore")
        suit = suit.merge(bk, on="tanaman", how="left")
    except Exception:
        pass

    # Syarat suhu, hujan, dan elevasi per tanaman (opsional)
    for nama in ["crop_requirements_final.csv", "crop_requirements_ecocrop.csv"]:
        try:
            iq = pd.read_csv(DATA_DIR / nama)
            kol_iq = ["t_abs_min", "t_opt_min", "t_opt_max", "t_abs_max",
                      "r_abs_min", "r_opt_min", "e_abs_min", "e_abs_max", "e_opt_min", "e_opt_max"]
            if not all(c in iq.columns for c in ["tanaman"] + kol_iq):
                continue
            iq = iq[["tanaman"] + kol_iq].drop_duplicates("tanaman")
            suit = suit.drop(columns=[c for c in kol_iq if c in suit.columns], errors="ignore")
            suit = suit.merge(iq, on="tanaman", how="left")
            break
        except Exception:
            continue

    try:
        konteks = pd.read_csv(DATA_DIR / "konteks_provinsi.csv")
    except Exception:
        konteks = None

    return suit, grid, luas, konteks


# ------------------------------------------------------------
# KETERANGAN TANAH
# ------------------------------------------------------------

def _g(x):
    return f"{x:g}"


def ket_suhu(x):
    t = x.get("temp_mean")
    kol = ["t_abs_min", "t_opt_min", "t_opt_max", "t_abs_max"]
    if pd.isna(t) or any(pd.isna(x.get(c)) for c in kol):
        return ""
    if t < x["t_abs_min"] or t > x["t_abs_max"]:
        status = "Di luar batas"
    elif t < x["t_opt_min"]:
        status = "Di bawah optimum"
    elif t > x["t_opt_max"]:
        status = "Di atas optimum"
    else:
        status = "Sesuai"
    return f"{status} ({t:.1f} °C di pusat grid; optimum {_g(x['t_opt_min'])}-{_g(x['t_opt_max'])})"


def ket_hujan(x):
    h = x.get("rain_tahun_mean")
    if pd.isna(h) or pd.isna(x.get("r_abs_min")) or pd.isna(x.get("r_opt_min")):
        return ""
    if h < x["r_abs_min"]:
        status = "Di bawah batas"
    elif h < x["r_opt_min"]:
        status = "Di bawah optimum"
    else:
        status = "Cukup"
    return f"{status} ({h:,.0f} mm/th; minimum optimum {_g(x['r_opt_min'])})"


def ket_elevasi(x):
    e = x.get("elevation_m")

    if pd.isna(e) or pd.isna(x.get("e_abs_min")) or pd.isna(x.get("e_abs_max")):
        return ""

    b = x.get("bagian_sel_cocok")

    if x["e_abs_min"] <= e <= x["e_abs_max"]:
        status = "Dalam batas"
    elif pd.notna(b) and b > 0:
        status = "Sebagian sel dalam batas"
    else:
        status = "Di luar batas"

    teks = f"{status} ({e:,.0f} m di pusat grid; batas {_g(x['e_abs_min'])}-{_g(x['e_abs_max'])}"
    if pd.notna(x.get("e_opt_min")) and pd.notna(x.get("e_opt_max")):
        teks += f"; optimum {_g(x['e_opt_min'])}-{_g(x['e_opt_max'])}"
    if pd.notna(b):
        teks += f"; {b * 100:.0f}% bagian sel cocok"
    return teks + ")"


def ket_air(x):
    """Jumlah bulan kering per tahun dibandingkan dengan toleransi tanaman (keterangan)."""
    bk = x.get("bulan_kering_per_tahun")
    opt = x.get("kering_opt_maks")
    abs_max = x.get("kering_abs_maks")

    if pd.isna(bk) or pd.isna(opt) or pd.isna(abs_max):
        return ""

    h, rmin = x.get("rain_tahun_mean"), x.get("r_abs_min")

    if pd.notna(h) and pd.notna(rmin) and h <= rmin:
        status = "Hujan di bawah batas, butuh irigasi"
    elif bk <= opt:
        status = "Sesuai"
    elif bk < abs_max:
        status = "Melebihi optimum"
    else:
        status = "Melebihi batas bulan kering, butuh irigasi"

    return (
        f"{status} ({bk:.1f} bulan kering/th; "
        f"optimum maksimum {_g(opt)}; batas toleransi {_g(abs_max)})"
    )


def ket_ph(x):
    p = x.get("ph_0_30")

    kolom = [
        "ph_opt_min", "ph_opt_max",
        "ph_abs_min", "ph_abs_max"
    ]

    if pd.isna(p) or any(pd.isna(x.get(c)) for c in kolom):
        return TEKS_PH.get(x.get("catatan_ph"), "")

    if p < x["ph_abs_min"]:
        status = "Di bawah batas"
    elif p > x["ph_abs_max"]:
        status = "Di atas batas"
    elif p < x["ph_opt_min"]:
        status = "Di bawah optimum"
    elif p > x["ph_opt_max"]:
        status = "Di atas optimum"
    else:
        status = "Sesuai"

    return (
        f"{status} ({p:.1f}; optimum "
        f"{_g(x['ph_opt_min'])}-{_g(x['ph_opt_max'])})"
    )


def ket_tekstur(x):
    c = x.get("catatan_tekstur")

    if c == "tekstur_tidak_diketahui" or pd.isna(x.get("tekstur_optimum")):
        return "Syarat tekstur belum tercatat"

    opt = ", ".join(
        ID_TEKS.get(w.strip(), w.strip())
        for w in str(x["tekstur_optimum"]).split(",")
    )

    status = {
        "tekstur_sesuai_optimum": "Sesuai",
        "tekstur_di_luar_optimum": "Di luar optimum",
        "tekstur_di_luar_toleransi": "Di luar toleransi"
    }.get(c, "")

    dekat = ""
    if status != "Sesuai" and pd.notna(x.get("tekstur_dekat_batas")):
        if bool(x.get("tekstur_dekat_batas")):
            dekat = " (dekat batas kelas)"

    clay = x.get("clay_0_30")
    clay_text = f"{clay / 10:.0f}%" if pd.notna(clay) else "-"

    return (
        f"{status}{dekat} "
        f"(liat {clay_text}; optimum: {opt})"
    )


def norm(x):
    x = re.sub(r"\bdaerah istimewa\b|\bdki\b|\bdi\b|[^a-z ]", " ", str(x).lower())
    return re.sub(r"\s+", " ", x.replace("kepulauan", "kep")).strip()


def gabung_konteks(df, k):
    if k is None or "provinsi" not in df.columns:
        return df
    df = df.copy()
    df["kunci"] = df["provinsi"].map(norm)
    return df.merge(k, on=["tanaman", "kunci"], how="left")


def ket_konteks(x):
    if pd.isna(x.get("ktx_status")):
        return "Tidak ada data pembanding (BPS)"
    v = x.get("ktx_nilai")
    if pd.isna(v):
        return "Tidak tercatat di BPS (kemungkinan tidak ada tanaman ini)"
    teks = f"{v:,.0f}".replace(",", ".") + f" {x['ktx_satuan']} ({int(x['ktx_tahun'])})"
    if pd.notna(x.get("ktx_persen")):
        teks += f"; {x['ktx_persen']:.1f}% dari Indonesia"
    if pd.notna(x.get("ktx_peringkat")):
        teks += f"; peringkat {int(x['ktx_peringkat'])}"
    return teks


# Faktor pembatas utama: diturunkan dari status Suhu, Hujan, Elevasi, Air, dan pH
FAKTOR = [("Elevasi", 1.0), ("Suhu", 1.0), ("Air", 1.0), ("Hujan", 1.0), ("pH", 0.9)]

_MERAH = ["di luar batas", "di bawah batas", "di atas batas", "melebihi batas",
          "di luar toleransi", "kekurangan air", "butuh irigasi", "perlu pengapuran"]
_KUNING = ["optimum", "sebagian", "melebihi", "dekat batas"]


def _sev(teks):
    t = str(teks if teks is not None else "").split(" (")[0].strip().lower()
    if not t or t == "nan":
        return 0
    if any(k in t for k in _MERAH):
        return 2
    if any(k in t for k in _KUNING):
        return 1
    return 0


def faktor_pembatas(x):
    """Faktor dengan status terburuk. pH diberi bobot sedikit lebih rendah karena tidak masuk skor."""
    terbaik, nilai = None, 0.0
    for kol, bobot in FAKTOR:
        s = _sev(x.get(kol)) * bobot
        if s > nilai:
            terbaik, nilai = kol, s
    if terbaik is None:
        return "Tidak ada (semua faktor sesuai)"
    status = str(x.get(terbaik)).split(" (")[0].strip()
    teks = f"{terbaik}: {status[:1].lower() + status[1:]}"
    if terbaik == "pH":
        teks += " (tidak memengaruhi skor)"
    return teks


@st.cache_data
def tambah_keterangan(df):
    df = df.copy()

    if all(c in df.columns for c in ["t_opt_min", "r_abs_min", "e_abs_min"]):
        df["Suhu"] = df.apply(ket_suhu, axis=1)
        df["Hujan"] = df.apply(ket_hujan, axis=1)
        df["Elevasi"] = df.apply(ket_elevasi, axis=1)

    if "ktx_status" in df:
        df[KONTEKS] = df.apply(ket_konteks, axis=1)

    if "catatan_ph" in df:
        df["pH"] = df.apply(ket_ph, axis=1)

    if "catatan_tekstur" in df:
        df["Tekstur"] = df.apply(ket_tekstur, axis=1)

    if "info_drainase" in df:
        df["Drainase"] = df["info_drainase"]

    if all(c in df.columns for c in ["kering_opt_maks", "kering_abs_maks", "bulan_kering_per_tahun"]):
        df["Air"] = df.apply(ket_air, axis=1)

    elif "kendala_air" in df:
        df["Air"] = np.where(
            df["kendala_air"].fillna(False).astype(bool),
            "Kekurangan air (bulan kering melebihi batas), butuh irigasi",
            ""
        )


    if any(c in df.columns for c in ["Suhu", "Hujan", "Elevasi", "Air", "pH"]):
        df["Faktor pembatas"] = df.apply(faktor_pembatas, axis=1)
    else:
        df["Faktor pembatas"] = ""

    if "Air" in df.columns:
        df["butuh_irigasi"] = df["Air"].fillna("").str.contains("irigasi")
    else:
        df["butuh_irigasi"] = False

    return df



# ------------------------------------------------------------
# BACA DATA
# ------------------------------------------------------------

try:
    suit, grid, luas, konteks = muat()
    suit = tambah_keterangan(gabung_konteks(suit, konteks))

except Exception as e:
    st.error(
        f"Data tidak bisa dibaca dari {DATA_DIR}. Pastikan "
        "agromatch_final.parquet, grid_profile.parquet, dan "
        f"crops_cleaned.parquet ada. Detail: {e}"
    )
    st.stop()

KET = [
    c for c in ["Suhu", "Hujan", "Elevasi", "Air", "pH", "Tekstur", "Drainase"]
    if c in suit.columns
]


def lebar_kolom(seri, judul, minimum=90, maksimum=560):
    """Perkiraan lebar kolom berdasarkan teks terpanjang yang ditampilkan."""
    nilai = seri.dropna().astype(str).tolist()
    panjang = max([len(str(judul))] + [len(v) for v in nilai])
    return min(max(panjang * 7 + 30, minimum), maksimum)



# ------------------------------------------------------------
# KOMPONEN TAMPILAN (hanya presentasi, tidak mengubah data)
# ------------------------------------------------------------

def _aman(v):
    """Teks aman untuk HTML dan tidak terbaca sebagai markdown/LaTeX."""
    return escape(str(v)).replace("$", "&#36;")


def judul_bagian(teks, sub=None):
    s = f"<p>{_aman(sub)}</p>" if sub else ""
    st.markdown(f'<div class="sec"><h3>{_aman(teks)}</h3>{s}</div>', unsafe_allow_html=True)


def label_kecil(teks):
    st.markdown(f'<div class="sec-label">{_aman(teks)}</div>', unsafe_allow_html=True)


def kartu_html(ikon, label, nilai, satuan="", aksen="#5a9a62"):
    sat = f"<small>{_aman(satuan)}</small>" if satuan else ""
    return (
        f'<div class="card" style="--accent:{aksen}">'
        f'<div class="lb"><span class="ic">{ikon}</span>{_aman(label)}</div>'
        f'<div class="nv">{_aman(nilai)}{sat}</div></div>'
    )


def tampil_kartu(daftar):
    st.markdown('<div class="cards">' + "".join(daftar) + "</div>", unsafe_allow_html=True)


def _kelas_status(teks):
    """Warna badge dari kata status pada keterangan (hanya tampilan)."""
    t = str(teks).lower()
    if any(k in t for k in ["di luar batas", "di bawah batas", "di atas batas", "melebihi batas",
                            "di luar toleransi", "kekurangan air", "butuh irigasi", "perlu pengapuran"]):
        return "r"
    if any(k in t for k in ["optimum", "sebagian", "dekat batas"]):
        return "y"
    if t.startswith(("sesuai", "cukup", "dalam batas", "ph sesuai")):
        return "g"
    return "n"


def badge_html(teks):
    t = "" if teks is None else str(teks).strip()
    if t in ("", "-", "nan"):
        return "-"
    if " (" in t:
        status, sisa = t.split(" (", 1)
        sisa = "(" + sisa
    else:
        status, sisa = t, ""
    if not status.strip():
        return f'<div class="bs">{_aman(sisa)}</div>'
    out = f'<span class="bd {_kelas_status(status)}">{_aman(status)}</span>'
    if sisa:
        out += f'<div class="bs">{_aman(sisa)}</div>'
    return out


def tabel_html(df, kolom_skor=None, warna_bar="#5a9a62", kolom_badge=()):
    """Tabel light theme: header hijau lembut, baris selang-seling, progress bar skor, badge status."""
    kepala = []
    for c in df.columns:
        lb = lebar_kolom(df[c], c, minimum=90, maksimum=300)
        if c in kolom_badge:
            lb = min(lb, 260)
        kepala.append(f'<th style="min-width:{lb}px">{_aman(c)}</th>')
    baris = []
    for _, row in df.iterrows():
        sel = []
        for c in df.columns:
            v = row[c]
            if kolom_skor and c in ([kolom_skor] if isinstance(kolom_skor, str) else kolom_skor):
                if pd.notna(v):
                    pct = max(0.0, min(float(v), 1.0)) * 100
                    sel.append(
                        f'<td><div class="sk"><div class="bar"><span style="width:{pct:.0f}%;background:{warna_bar}"></span></div>'
                        f"<b>{float(v):.2f}</b></div></td>"
                    )
                else:
                    sel.append("<td>-</td>")
            elif c in kolom_badge:
                sel.append(f"<td>{badge_html(v)}</td>")
            else:
                teks = "-" if (v is None or (not isinstance(v, str) and pd.isna(v)) or str(v) == "") else v
                kls = ' class="nm"' if c in ("Tanaman", "Informasi", "Parameter") else ""
                sel.append(f"<td{kls}>{_aman(teks)}</td>")
        baris.append("<tr>" + "".join(sel) + "</tr>")
    return (
        '<div class="tw"><table><thead><tr>' + "".join(kepala) + "</tr></thead><tbody>"
        + "".join(baris) + "</tbody></table></div>"
    )


def ringkasan_html(r):
    """Kartu ringkasan hasil untuk satu lokasi."""
    if r.empty:
        return ""
    hitung = {k: int((r["kelas"] == k).sum()) for k in KELAS}
    terbaik = r.dropna(subset=["skor"]).sort_values("skor", ascending=False, kind="stable").head(1)
    utama = ""
    if not terbaik.empty:
        b = terbaik.iloc[0]
        utama = (
            '<div class="sum-t">🏆 Tanaman paling sesuai di lokasi ini</div>'
            f'<div class="sum-n">{_aman(b["tanaman"])} <small>skor {float(b["skor"]):.2f} · {_aman(b["kelas"])}</small></div>'
        )
    chips = "".join(
        f'<span class="sc">{badge_kelas(k, 16)}<b>{hitung[k]}</b> {k.lower()}</span>'
        for k in KELAS
    )
    return f'<div class="sum"><div>{utama}</div><div class="sum-c">{chips}</div></div>'


def dist_html(p):
    """Panel distribusi kelas kesesuaian (bar bertumpuk + rincian)."""
    total = len(p)
    if not total:
        return ""
    hitung = {k: int((p["kelas"] == k).sum()) for k in KELAS}
    seg = "".join(
        f'<span style="width:{hitung[k] / total * 100:.2f}%;background:{HEX_KELAS[k]}"></span>'
        for k in KELAS if hitung[k]
    )
    baris = ""
    for k in KELAS:
        n_txt = f"{hitung[k]:,}".replace(",", ".")
        baris += (f'<div class="dr">{badge_kelas(k, 16)}<span style="margin-left:.4rem">{k}</span>'
                  f'<span class="n">{n_txt} <small>({hitung[k] / total * 100:.1f}%)</small></span></div>')
    tot_txt = f"{total:,}".replace(",", ".")
    return (f'<div class="dist"><h4>Distribusi kelas</h4><div class="tot">{tot_txt} area</div>'
            f'<div class="stack">{seg}</div>{baris}</div>')


def zoom_otomatis(df):
    """Zoom peta menyesuaikan sebaran titik (dipakai saat satu provinsi dipilih)."""
    if df.empty:
        return 3.6
    span = max(df["latitude"].max() - df["latitude"].min(), df["longitude"].max() - df["longitude"].min())
    for batas, z in [(0.4, 9), (1, 8), (2, 7), (4, 6), (8, 5), (14, 4.4)]:
        if span < batas:
            return z
    return 3.6




# ------------------------------------------------------------
# TAMBAHAN TAMPILAN: warna, ikon, mini-grafik, kartu, profil, laporan
# ------------------------------------------------------------

daftar_prov = (
    sorted(suit["provinsi"].dropna().unique())
    if "provinsi" in suit.columns else []
)
daftar_tanaman = sorted(suit["tanaman"].dropna().unique())

_kol_ll = [c for c in ["latitude", "longitude"] if c not in suit.columns]
sg = (
    suit.merge(grid[["grid_id"] + _kol_ll], on="grid_id", how="left")
    if _kol_ll else suit
)

_TITIK_WARNA = [(0.0, (214, 69, 65)), (0.5, (242, 194, 48)), (1.0, (27, 122, 60))]
RANGE_HEAT = [[214, 69, 65], [236, 130, 60], [242, 194, 48], [170, 207, 86], [90, 165, 80], [27, 122, 60]]

RGB_TEKS = {
    "Sangat sesuai": [27, 122, 60, 255],
    "Sesuai": [92, 165, 60, 255],
    "Marginal": [214, 150, 0, 255],
    "Tidak sesuai": [214, 69, 65, 255],
}

TOOLTIP = {
    "html": (
        "<div style='font-family:sans-serif;min-width:160px'>"
        "<div style='font-weight:700;margin-bottom:4px'>Area: {grid_id}</div>"
        "<div>Kelas: <b>{kelas}</b></div>"
        "<div>Skor: <b>{skor_txt}</b></div>"
        "<div>Elevasi: <b>{elev_txt} m</b></div></div>"
    ),
    "style": {
        "backgroundColor": "#ffffff", "color": "#1f2d1f", "border": "1px solid #d9e5d4",
        "borderRadius": "10px", "padding": "8px 10px",
        "boxShadow": "0 4px 14px rgba(0,0,0,.15)", "fontSize": "13px",
    },
}


def warna_skor(v, a=215):
    """Gradasi kontinu merah, kuning, hijau menurut skor 0 sampai 1."""
    if v is None or pd.isna(v):
        return [150, 150, 150, 120]
    v = max(0.0, min(float(v), 1.0))
    for (x0, c0), (x1, c1) in zip(_TITIK_WARNA, _TITIK_WARNA[1:]):
        if v <= x1:
            t = (v - x0) / (x1 - x0)
            return [int(c0[i] + (c1[i] - c0[i]) * t) for i in range(3)] + [a]
    return [27, 122, 60, a]


# Bentuk beda per kelas: lingkaran+centang, kotak+centang, segitiga+tanda seru, segi delapan+silang
_PATH_KELAS = {
    "Sangat sesuai": "M3 32A29 29 0 1 0 61 32A29 29 0 1 0 3 32Z M16 33L22 27L29 34L43 19L49 25L29 46Z",
    "Sesuai": "M12 4H52A8 8 0 0 1 60 12V52A8 8 0 0 1 52 60H12A8 8 0 0 1 4 52V12A8 8 0 0 1 12 4Z "
              "M16 33L22 27L29 34L43 19L49 25L29 46Z",
    "Marginal": "M32 3L62 58H2Z M29 23H35L34 40H30Z M29 45H35V52H29Z",
    "Tidak sesuai": "M21 3H43L61 21V43L43 61H21L3 43V21Z "
                    "M20 25L25 20L32 27L39 20L44 25L37 32L44 39L39 44L32 37L25 44L20 39L27 32Z",
}


def badge_kelas(kelas, px=18):
    """Ikon kelas berwarna (HTML) dengan bentuk dan glyph berbeda, ramah buta warna."""
    d = _PATH_KELAS.get(kelas)
    if not d:
        return ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{px}" height="{px}" viewBox="0 0 64 64" '
        f'aria-hidden="true" style="vertical-align:-0.28em;flex:none">'
        f'<path d="{d}" fill="{HEX_BADGE[kelas]}" fill-rule="evenodd"/></svg>'
    )


def judul_kelas(kelas, n, teks=None):
    t = teks or f"{kelas} ({n} tanaman)"
    return (f'<div class="sec-label" style="display:flex;align-items:center;gap:.45rem;margin:.9rem 0 .4rem 0">'
            f'{badge_kelas(kelas, 20)}<span>{_aman(t)}</span></div>')


@st.cache_data(show_spinner=False)
def atlas_kelas():
    """Atlas ikon PNG (4 bentuk) untuk IconLayer peta, dibuat dengan PIL (sudah ikut Streamlit)."""
    import base64
    import io
    from PIL import Image, ImageDraw
    S, W = 8, 64 * 8
    im = Image.new("RGBA", (W * 4, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cek = [(16, 33), (22, 27), (29, 34), (43, 19), (49, 25), (29, 46)]
    xx = [(20, 25), (25, 20), (32, 27), (39, 20), (44, 25), (37, 32), (44, 39), (39, 44),
          (32, 37), (25, 44), (20, 39), (27, 32)]
    seru = [(29, 23), (35, 23), (34, 40), (30, 40)]
    titik = [(29, 45), (35, 45), (35, 52), (29, 52)]
    segi8 = [(21, 3), (43, 3), (61, 21), (61, 43), (43, 61), (21, 61), (3, 43), (3, 21)]
    segi3 = [(32, 3), (62, 58), (2, 58)]

    def P(pts, i):
        return [(x * S + i * W, y * S) for x, y in pts]

    putih, bolong = (255, 255, 255, 255), (0, 0, 0, 0)
    d.ellipse((3 * S, 3 * S, 61 * S, 61 * S), fill=putih)
    d.polygon(P(cek, 0), fill=bolong)
    d.rounded_rectangle((W + 4 * S, 4 * S, W + 60 * S, 60 * S), radius=8 * S, fill=putih)
    d.polygon(P(cek, 1), fill=bolong)
    d.polygon(P(segi3, 2), fill=putih)
    d.polygon(P(seru, 2), fill=bolong)
    d.polygon(P(titik, 2), fill=bolong)
    d.polygon(P(segi8, 3), fill=putih)
    d.polygon(P(xx, 3), fill=bolong)
    im = im.resize((128 * 4, 128), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    mapping = {k: {"x": i * 128, "y": 0, "width": 128, "height": 128, "mask": True}
               for i, k in enumerate(KELAS)}
    return url, mapping


def _n(x):
    try:
        return None if x is None or pd.isna(x) else float(x)
    except Exception:
        return None


def zona(v, amin, omin, omax, amax):
    """g = dalam optimum, y = dalam batas tetapi di luar optimum, r = di luar batas."""
    if (amin is not None and v < amin) or (amax is not None and v > amax):
        return "r"
    if (omin is not None and v < omin) or (omax is not None and v > omax):
        return "y"
    return "g"


def _rng(a, b, fmt):
    if a is None and b is None:
        return ""
    if b is None:
        return "≥ " + fmt.format(a)
    if a is None:
        return "≤ " + fmt.format(b)
    return fmt.format(a) + "–" + fmt.format(b)


def rentang_html(nama, ikon, v, amin, omin, omax, amax, fmt="{:.1f}", sat="", nol=False):
    """Mini-grafik: posisi nilai lokasi terhadap batas (kuning) dan optimum (hijau) tanaman."""
    v = _n(v)
    if v is None:
        return ""
    amin, omin, omax, amax = _n(amin), _n(omin), _n(omax), _n(amax)
    titik = [z for z in (amin, omin, omax, amax, v) if z is not None]
    lo, hi = min(titik), max(titik)
    pad = ((hi - lo) or 1.0) * 0.08
    lo, hi = lo - pad, hi + pad
    if nol:
        lo = max(lo, 0.0) if min(titik) >= 0 else lo
    rentang = (hi - lo) or 1.0

    def pos(x):
        return (min(max(x, lo), hi) - lo) / rentang * 100

    a1 = pos(amin) if amin is not None else 0.0
    a2 = pos(amax) if amax is not None else 100.0
    ob = omin if omin is not None else (amin if amin is not None else lo)
    oa = omax if omax is not None else (amax if amax is not None else hi)
    o1, o2 = pos(ob), pos(oa)
    z = zona(v, amin, omin, omax, amax)
    teks_v = fmt.format(v) + sat
    ax_batas = _rng(amin, amax, fmt)
    ax_opt = _rng(omin, omax, fmt)
    return (
        '<div class="rg"><div class="rt">'
        f"<span>{ikon} {_aman(nama)}</span>"
        f'<span class="bd {z}">{_aman(teks_v)}</span></div>'
        '<div class="tr"><div class="zn">'
        f'<span class="ab" style="left:{a1:.1f}%;width:{max(a2 - a1, 0):.1f}%"></span>'
        f'<span class="op" style="left:{o1:.1f}%;width:{max(o2 - o1, 0):.1f}%"></span></div>'
        f'<span class="mk {z}" style="left:{pos(v):.1f}%"></span></div>'
        f'<div class="ax"><span>batas {_aman(ax_batas)}</span><span>optimum {_aman(ax_opt)}</span></div></div>'
    )


def rentang_tanaman(x):
    """Mini-grafik suhu, elevasi, hujan, bulan kering, dan pH untuk satu baris tanaman di satu lokasi."""
    g = x.get
    out = [
        rentang_html("Suhu", "🌡️", g("temp_mean"), g("t_abs_min"), g("t_opt_min"), g("t_opt_max"), g("t_abs_max"), "{:.1f}", " °C"),
        rentang_html("Elevasi", "⛰️", g("elevation_m"), g("e_abs_min"), g("e_opt_min"), g("e_opt_max"), g("e_abs_max"), "{:,.0f}", " m"),
        rentang_html("Hujan per tahun", "🌧️", g("rain_tahun_mean"), g("r_abs_min"), g("r_opt_min"), None, None, "{:,.0f}", " mm", nol=True),
    ]
    if _n(g("kering_abs_maks")) is not None and _n(g("kering_opt_maks")) is not None:
        out.append(rentang_html("Bulan kering", "☀️", g("bulan_kering_per_tahun"), 0, 0, g("kering_opt_maks"), g("kering_abs_maks"), "{:.1f}", " bln/th", nol=True))
    out.append(rentang_html("pH tanah", "🧪", g("ph_0_30"), g("ph_abs_min"), g("ph_opt_min"), g("ph_opt_max"), g("ph_abs_max"), "{:.1f}", ""))
    return "".join(o for o in out if o)


KUNCI_RENTANG = (
    '<div class="rg-key"><span><i style="background:#8fd18a"></i>optimum</span>'
    '<span><i style="background:#fbeaa8"></i>masih dalam batas</span>'
    '<span><i style="background:#f6d3d0"></i>di luar batas</span>'
    '<span><i style="background:#1b5e2f;width:6px;height:14px"></i>nilai lokasi</span></div>'
)


def status_pendek(teks):
    """Status singkat dengan ikon (tidak hanya warna) untuk tabel interaktif."""
    t = "" if teks is None or (not isinstance(teks, str) and pd.isna(teks)) else str(teks).strip()
    if not t:
        return "-"
    status = t.split(" (")[0].strip()
    ikon = {"r": "⛔", "y": "⚠️", "g": "✅", "n": "•"}[_kelas_status(status)]
    return f"{ikon} {status}"


def kartu_tanaman_html(x, kk=None):
    """Kartu satu tanaman: kelas, skor, faktor pembatas utama, dan mini-grafik rentang."""
    kelas = str(x.get("kelas", "-"))
    hx = HEX_KELAS.get(kelas, "#5a9a62")
    s = x.get("skor")
    bar = ""
    if s is not None and pd.notna(s):
        pct = max(0.0, min(float(s), 1.0)) * 100
        bar = (f'<div class="sk"><div class="bar"><span style="width:{pct:.0f}%;background:{hx}"></span></div>'
               f"<b>{float(s):.2f}</b></div>")
    fp = x.get("Faktor pembatas")
    fp_html = f'<div class="cc-f">🚧 <b>Faktor pembatas utama:</b> {_aman(fp)}</div>' if isinstance(fp, str) and fp else ""
    kon = ""
    if kk and hasattr(x, "index") and kk in x.index:
        v = x.get(kk)
        if isinstance(v, str) and v and v != "-":
            kon = f'<div class="cc-k">📊 {_aman(v)}</div>'
    sentra = ""
    kp = _n(x.get("ktx_persen"))
    if kelas == "Tidak sesuai" and kp is not None and kp >= 5:
        sentra = f'<div class="cc-s">🌾 Komoditas sentra provinsi ({kp:.0f}% dari Indonesia)</div>'
    return (
        f'<div class="cc" style="--accent:{hx}">'
        f'<div class="cc-h"><span class="cc-n">{_aman(x.get("tanaman", "-"))}</span>'
        f'<span class="bd n" style="border:1px solid {hx};display:inline-flex;align-items:center;gap:.35rem">'
        f'{badge_kelas(kelas, 16)} {_aman(kelas)}</span></div>'
        f"{sentra}{bar}{fp_html}{rentang_tanaman(x)}{kon}</div>"
    )


def kartu_grup_html(df, kk=None):
    return '<div class="cc-grid">' + "".join(kartu_tanaman_html(row, kk) for _, row in df.iterrows()) + "</div>"


def profil_iklim(g):
    """Ringkasan profil iklim lokasi (kategori ini indikatif, bukan klasifikasi resmi)."""
    e, t = _n(g.get("elevation_m")), _n(g.get("temp_mean"))
    h, bk = _n(g.get("rain_tahun_mean")), _n(g.get("bulan_kering_per_tahun"))
    item, frasa = [], []
    if e is not None:
        kat = "Dataran rendah" if e < 200 else "Dataran menengah" if e < 700 else "Dataran tinggi"
        item.append(("Ketinggian", f"{kat} ({e:,.0f} m)"))
        frasa.append(kat.lower())
    if t is not None:
        sj = "panas" if t >= 26 else "hangat" if t >= 22 else "sejuk" if t >= 18 else "dingin"
        item.append(("Suhu", f"{sj.capitalize()} ({t:.1f} °C rata-rata)"))
        frasa.append(sj)
    if h is not None:
        ch = ("kering sampai agak kering" if h < 1500 else "sedang" if h < 2500
              else "basah" if h < 3500 else "sangat basah")
        item.append(("Hujan", f"{ch.capitalize()} ({h:,.0f} mm per tahun)"))
        frasa.append(f"hujan {ch}")
    if bk is not None:
        mu = ("Basah hampir sepanjang tahun" if bk < 2 else "Musim kering pendek" if bk < 4
              else "Musim kering nyata" if bk < 6 else "Musim kering panjang")
        item.append(("Musim", f"{mu} (±{bk:.0f} bulan kering, ±{max(0, 12 - bk):.0f} bulan basah)"))
    return item, ", ".join(frasa)


def profil_html(g, judul="Profil iklim lokasi"):
    item, frasa = profil_iklim(g)
    if not item:
        return ""
    sel = "".join(f'<div class="pi"><small>{_aman(a)}</small><b>{_aman(b)}</b></div>' for a, b in item)
    return (
        f'<div class="prof"><div class="pt">{_aman(judul)}</div>'
        f'<div class="ps">Lokasi ini: {_aman(frasa)}. Bulan kering = bulan dengan hujan di bawah 100 mm.</div>'
        f'<div class="pg">{sel}</div></div>'
    )


def panel_perhatian(daftar):
    if not daftar:
        return '<div class="okp">✅ Tidak ada peringatan khusus untuk lokasi ini.</div>'
    li = "".join(f"<li>{_aman(t)}</li>" for t in daftar)
    return f'<div class="warn"><div class="wt">⚠️ Perhatian ({len(daftar)})</div><ul>{li}</ul></div>'


def legend_peta(p, bentuk=False, modus="Titik per kelas"):
    hitung_p = {k: int((p["kelas"] == k).sum()) for k in KELAS}
    if modus == "Titik per kelas":
        if bentuk:
            leg = "".join(
                f'<span class="i">{badge_kelas(k, 20)}'
                f' {k} <b>({f"{hitung_p[k]:,}".replace(",", ".")})</b></span>' for k in KELAS
            )
        else:
            leg = "".join(
                f'<span class="i"><i style="background:{HEX_KELAS[k]}"></i>{k} '
                f'<b>({f"{hitung_p[k]:,}".replace(",", ".")})</b></span>' for k in KELAS
            )
    else:
        leg = '<span class="i">Skor 0 <span class="grad"></span> 1</span>'
    return f'<div class="legend"><span class="t">Legenda</span>{leg}</div>'


def pilih_titik(key, kolom=None, indeks=0):
    """Pilih lokasi lewat provinsi lalu titik; mengembalikan satu baris profil lokasi."""
    k1, k2 = kolom if kolom else (st, st)
    pv = k1.selectbox("Provinsi", daftar_prov, index=indeks % len(daftar_prov), key=f"{key}_prov")
    id_prov = suit.loc[suit["provinsi"] == pv, "grid_id"].unique()
    gp_ = grid[grid["grid_id"].isin(id_prov)].sort_values("elevation_m").copy()
    ids = gp_["grid_id"].astype(str).tolist()
    nama = {
        str(r_["grid_id"]): f"{r_['latitude']:.1f}, {r_['longitude']:.1f}  |  elevasi {r_['elevation_m']:,.0f} m"
        for _, r_ in gp_.iterrows()
    }
    pilih = k2.selectbox(
        f"Titik lokasi di {pv} ({len(ids)} area, urut dari elevasi terendah)",
        ids, format_func=lambda i: nama.get(i, i), key=f"{key}_grid",
    )
    return gp_.loc[gp_["grid_id"].astype(str) == pilih].iloc[0]


def pilih_dari_peta():
    """Pilih lokasi dengan mengklik titik pada peta."""
    dasar = grid[["grid_id", "latitude", "longitude", "elevation_m", "temp_mean"]].copy()
    dasar["grid_id"] = dasar["grid_id"].astype(str)
    dasar["kelas"] = "Klik untuk memilih"
    dasar["skor_txt"] = dasar["temp_mean"].map(lambda v: f"{v:.1f} °C" if pd.notna(v) else "-")
    dasar["elev_txt"] = dasar["elevation_m"].map(lambda v: f"{v:,.0f}" if pd.notna(v) else "-")
    dasar["warna"] = [[90, 154, 98, 200] for _ in range(len(dasar))]
    gk = st.session_state.get("klik_grid")
    if gk is None or gk not in set(dasar["grid_id"]):
        gk = dasar.iloc[len(dasar) // 2]["grid_id"]
    tip = dict(TOOLTIP)
    tip["html"] = (
        "<div style='font-family:sans-serif'><b>Area {grid_id}</b><br/>"
        "Elevasi: <b>{elev_txt} m</b><br/>Suhu: <b>{skor_txt}</b></div>"
    )
    layers = [pdk.Layer(
        "ScatterplotLayer", id="titik", data=dasar, get_position="[longitude, latitude]",
        get_fill_color="warna", get_line_color=[255, 255, 255, 230], stroked=True,
        line_width_min_pixels=1, get_radius=22000, radius_min_pixels=4, radius_max_pixels=12,
        pickable=True, auto_highlight=True, highlight_color=[47, 107, 58, 160],
    )]
    sel = dasar[dasar["grid_id"] == gk].head(1)
    if not sel.empty:
        layers.append(pdk.Layer(
            "ScatterplotLayer", id="pilih", data=sel[["latitude", "longitude"]],
            get_position="[longitude, latitude]", filled=False, stroked=True,
            get_line_color=[31, 45, 31, 255], line_width_min_pixels=3, get_radius=26000,
            radius_min_pixels=10, radius_max_pixels=22, pickable=False,
        ))
    deck = pdk.Deck(
        layers=layers,
        initial_view_state=pdk.ViewState(latitude=-2.5, longitude=118.0, zoom=3.6, min_zoom=2, max_zoom=10),
        map_provider="carto", map_style="light", tooltip=tip,
    )
    if not ADA_PILIH:
        st.info("Versi Streamlit ini belum mendukung klik pada peta. Perbarui dengan "
                "`pip install -U streamlit`, atau pakai cara pilih provinsi atau koordinat.")
    ev = tampil_peta(deck, "peta_klik_lokasi", klik=True)
    idk = id_klik(ev, "titik")
    if idk:
        st.session_state["klik_grid"] = idk
        gk = idk
    st.caption("Klik satu titik hijau pada peta untuk memilih lokasi. Lingkaran gelap menandai titik terpilih.")
    return grid.loc[grid["grid_id"].astype(str) == str(gk)].iloc[0]


def laporan_html(r, g, prov, perhatian, kk):
    """Laporan satu halaman per lokasi (HTML siap cetak; simpan sebagai PDF lewat dialog cetak)."""
    urut = r.assign(_o=r["kelas"].map({k: i for i, k in enumerate(KELAS)})).sort_values(
        ["_o", "skor"], ascending=[True, False])
    bagian = ""
    for k in KELAS[:3]:
        sub = urut[urut["kelas"] == k]
        if not sub.empty:
            bagian += (f'<div class="sec"><h3>{badge_kelas(k, 20)} {k} ({len(sub)} tanaman)</h3></div>'
                       + kartu_grup_html(sub, kk))
    tdk = urut[urut["kelas"] == "Tidak sesuai"]["tanaman"].tolist()
    if tdk:
        bagian += (f'<div class="kosong"><b>{badge_kelas("Tidak sesuai", 16)} Tidak sesuai ({len(tdk)}):</b> '
                   + _aman(", ".join(tdk)) + "</div>")
    kartu = "".join([
        kartu_html("⛰️", "Elevasi", f"{g['elevation_m']:,.0f}", "m", "#5a9a62"),
        kartu_html("🌡️", "Suhu rata-rata", f"{g['temp_mean']:.1f}", "°C", "#e0a030"),
        kartu_html("🌧️", "Hujan per tahun", f"{g['rain_tahun_mean']:,.0f}", "mm", "#4a8fc0"),
        kartu_html("☀️", "Bulan kering per tahun", f"{g['bulan_kering_per_tahun']:.1f}", "", "#c9893a"),
    ])
    judul = _aman(prov or "Lokasi terpilih")
    return (
        '<!doctype html><html lang="id"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>Laporan AgroMatch - {judul}</title>"
        f"<style>{CSS_UTAMA}{CSS_BARU}{CSS_CETAK}</style></head><body><div class=\"wrap\">"
        '<div class="noprint"><button onclick="window.print()">🖨️ Cetak atau simpan sebagai PDF</button></div>'
        f'<div class="hero"><div class="hero-ic">🌱</div><div><h1>Laporan lokasi: {judul}</h1>'
        f'<p>AgroMatch · titik {g["latitude"]:.2f}, {g["longitude"]:.2f} · dibuat {date.today().strftime("%d-%m-%Y")}</p></div></div>'
        f"<div class=\"cards\">{kartu}</div>"
        f"{ringkasan_html(r)}{panel_perhatian(perhatian)}{KUNCI_RENTANG}{bagian}"
        '<div class="foot">Skor menggambarkan kondisi alami tanpa pengelolaan (pengapuran, pemupukan, irigasi tidak terbaca). '
        "Satu area mewakili sel sekitar 50 km. Gunakan sebagai bahan pertimbangan awal.</div></div></body></html>"
    )


def tabel_hasil(df, kk):
    """Tabel interaktif hasil per tanaman (status singkat dengan ikon)."""
    df = df.reset_index(drop=True)
    d = pd.DataFrame({
        "Kelas": df["kelas"].map(lambda k: f"{SIMBOL.get(k, '')} {k}"),
        "Tanaman": df["tanaman"],
        "Skor": df["skor"],
        "Faktor pembatas utama": df["Faktor pembatas"],
    })
    for c in ["Suhu", "Hujan", "Elevasi", "Air", "pH", "Tekstur"]:
        if c in df.columns:
            d[c] = df[c].map(status_pendek)
    if kk in df.columns:
        d["Konteks provinsi" if kk == KONTEKS else "Luas panen nasional 2024 (ha)"] = df[kk]
    cfg = {
        "Skor": st.column_config.ProgressColumn("Skor", min_value=0.0, max_value=1.0, format="%.2f"),
        "Faktor pembatas utama": st.column_config.TextColumn("Faktor pembatas utama", width="medium"),
    }
    return d, cfg



# ------------------------------------------------------------
# HEADER
# ------------------------------------------------------------

st.markdown(
    '<div class="hero"><div class="hero-ic">🌱</div><div>'
    "<h1>AgroMatch</h1>"
    "<p>Kesesuaian iklim dan elevasi tanaman untuk lokasi di Indonesia</p>"
    "</div></div>",
    unsafe_allow_html=True,
)

tab1, tab2, tab4, tab3 = st.tabs(
    ["🌿  Cek lokasi", "🗺️  Peta per tanaman", "⚖️  Bandingkan", "📘  Catatan data"]
)


# ------------------------------------------------------------
# TAB 1: CEK LOKASI
# ------------------------------------------------------------

with tab1:

    cara = (["Pilih provinsi"] if daftar_prov else []) + ["Klik di peta", "Masukkan koordinat"]
    jarak = 0.0

    with st.container(border=True):
        label_kecil("Pilih lokasi")
        mode = st.radio("Cara memilih lokasi", cara, horizontal=True, key="cek_mode")

        if mode == "Pilih provinsi":
            f1, f2 = st.columns(2)
            g = pilih_titik("cek", (f1, f2))

        elif mode == "Klik di peta":
            g = pilih_dari_peta()

        else:
            c1, c2 = st.columns(2)
            lat = c1.number_input("Lintang (negatif = selatan)", -11.5, 6.5, 0.5, 0.1,
                                  format="%.2f", key="cek_lat")
            lon = c2.number_input("Bujur", 94.0, 141.5, 101.4, 0.1,
                                  format="%.2f", key="cek_lon")
            d2 = (
                (grid["latitude"] - lat) ** 2
                + ((grid["longitude"] - lon) * np.cos(np.radians(lat))) ** 2
            )
            g = grid.loc[d2.idxmin()]
            jarak = float(np.sqrt(d2.min()) * 111)

    r = suit[suit["grid_id"].astype(str) == str(g["grid_id"])].copy()
    prov = r["provinsi"].iloc[0] if "provinsi" in r and len(r) else None

    chips = ""
    if prov:
        chips += f'<span class="chip">📍 {_aman(prov)}</span>'
    if "ph_0_30" in r and len(r) and pd.notna(r["ph_0_30"].iloc[0]):
        chips += f'<span class="chip alt">pH tanah (0-30 cm, SoilGrids): {r["ph_0_30"].iloc[0]:.1f}</span>'
    if chips:
        st.markdown(chips, unsafe_allow_html=True)

    tampil_kartu([
        kartu_html("⛰️", "Elevasi", f"{g['elevation_m']:,.0f}", "m", "#5a9a62"),
        kartu_html("🌡️", "Suhu rata-rata", f"{g['temp_mean']:.1f}", "°C", "#e0a030"),
        kartu_html("🌧️", "Hujan per tahun", f"{g['rain_tahun_mean']:,.0f}", "mm", "#4a8fc0"),
        kartu_html("☀️", "Bulan kering per tahun", f"{g['bulan_kering_per_tahun']:.1f}", "", "#c9893a"),
    ])

    st.caption(
        f"Kode area: {g['grid_id']}"
        + (f", provinsi dominan: {prov}" if prov else "")
        + (f". Sekitar {jarak:,.0f} km dari titik Anda" if mode == "Masukkan koordinat" else "")
        + ". Bulan kering = bulan dengan hujan di bawah 100 mm. Satu area mewakili sel sekitar 50 km; relief di dalam sel dinilai dari sekitar 15 titik elevasi, sehingga "
        "dataran tinggi yang sempit masih bisa terlewat dan titik dekat perbatasan bisa berada di provinsi tetangga."
    )

    # Luas panen nasional
    r[LUAS] = (
        r["item_faostat"].map(luas)
        .map(lambda v: "-" if pd.isna(v) else f"{v:,.0f}".replace(",", "."))
    )
    kk = KONTEKS if KONTEKS in r.columns else LUAS

    mis = r.iloc[0:0]
    if "ktx_persen" in r.columns:
        mis = r[(r["kelas"] == "Tidak sesuai") & (r["ktx_persen"] >= 5)].sort_values("ktx_persen", ascending=False)

    # Semua peringatan digabung dalam satu panel
    perhatian = []
    if jarak > 60:
        perhatian.append(f"Titik Anda sekitar {jarak:,.0f} km dari pusat area terdekat, sehingga hasil kurang mewakili lokasi.")
    if pd.notna(g["rain_tahun_mean"]) and g["rain_tahun_mean"] > 8000:
        perhatian.append("Hujan area ini di atas 8.000 mm per tahun. Belum bisa dipastikan nyata atau bias sumber data.")
    n_irig = int(r["butuh_irigasi"].sum()) if "butuh_irigasi" in r.columns else 0
    if n_irig:
        perhatian.append(f"{n_irig} tanaman hanya bisa tumbuh dengan irigasi di lokasi ini (hujan atau bulan kering melewati batas).")
    if len(mis):
        perhatian.append(
            f"{len(mis)} tanaman adalah komoditas sentra provinsi ini (minimal 5% dari Indonesia) tetapi area ini tidak sesuai: "
            + ", ".join(mis["tanaman"].head(4)) + ("..." if len(mis) > 4 else ".")
        )
    st.markdown(panel_perhatian(perhatian), unsafe_allow_html=True)

    st.markdown(ringkasan_html(r), unsafe_allow_html=True)

    # Unduhan: CSV dan laporan satu halaman
    kolom_unduh = [c for c in ["kelas", "tanaman", "skor", "Faktor pembatas"] + KET + [kk] if c in r.columns]
    df_unduh = (
        r.assign(_o=r["kelas"].map({k: i for i, k in enumerate(KELAS)}))
        .sort_values(["_o", "skor"], ascending=[True, False])[kolom_unduh]
        .rename(columns={"kelas": "Kelas", "tanaman": "Tanaman", "skor": "Skor",
                         "Faktor pembatas": "Faktor pembatas utama"})
    )
    nama_berkas = re.sub(r"[^A-Za-z0-9]+", "_", str(prov or "lokasi")).strip("_") or "lokasi"
    u1, u2, _u3 = st.columns([1, 1.5, 4], gap="small")
    _u3.markdown('<span class="dlrow"></span>', unsafe_allow_html=True)
    with u1:
        st.download_button(
            "⬇️ Unduh CSV", df_unduh.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"rekomendasi_{nama_berkas}.csv", mime="text/csv", key="cek_unduh",
        )
    with u2:
        st.download_button(
            "🖨️ Laporan 1 halaman", laporan_html(r, g, prov, perhatian, kk).encode("utf-8"),
            file_name=f"laporan_{nama_berkas}.html", mime="text/html", key="cek_laporan",
        )

    # Saringan hasil
    with st.container(border=True):
        label_kecil("Saring hasil")
        s1, s2, s3, s4 = st.columns([1.7, 1.2, 1, 1])
        kelas_pilih = s1.multiselect("Kelas yang ditampilkan", KELAS, default=KELAS[:3], key="cek_kelas")
        min_skor = s2.slider("Skor minimal", 0.0, 1.0, 0.0, 0.05, key="cek_minskor")
        tanpa_irigasi = s3.checkbox("Tanpa irigasi", key="cek_tanpa_irigasi",
                                    help="Sembunyikan tanaman yang hanya bisa tumbuh dengan irigasi.")
        hanya_sentra = s4.checkbox("Hanya sentra provinsi", key="cek_sentra",
                                   disabled="ktx_persen" not in r.columns,
                                   help="Hanya tanaman yang provinsinya menyumbang minimal 5% dari Indonesia (BPS).")
        tampilan = st.radio("Tampilan", ["Tabel", "Kartu per tanaman"], horizontal=True, key="cek_tampilan",
                            help="Kartu lebih nyaman dibaca di layar HP.")

    rf = r[r["kelas"].isin(kelas_pilih)]
    rf = rf[rf["skor"].fillna(0) >= min_skor]
    if tanpa_irigasi and "butuh_irigasi" in rf.columns:
        rf = rf[~rf["butuh_irigasi"].fillna(False)]
    if hanya_sentra and "ktx_persen" in rf.columns:
        rf = rf[rf["ktx_persen"].fillna(0) >= 5]
    urut_kelas = {k: i for i, k in enumerate(KELAS)}
    rf = rf.assign(_o=rf["kelas"].map(urut_kelas)).sort_values(["_o", "skor"], ascending=[True, False])

    # Sentra provinsi yang tidak sesuai: ikut saringan yang sama. Bila kelas "Tidak sesuai" sudah
    # ditampilkan, tanaman ini sudah ada di sana (diberi tanda 🌾), jadi tidak ditampilkan dua kali.
    mis_sep = mis.iloc[0:0]
    if len(mis) and "Tidak sesuai" not in kelas_pilih:
        mis_sep = mis[mis["skor"].fillna(0) >= min_skor]
        if tanpa_irigasi and "butuh_irigasi" in mis_sep.columns:
            mis_sep = mis_sep[~mis_sep["butuh_irigasi"].fillna(False)]
    n_tampil = len(rf) + len(mis_sep)
    ket_hitung = f"Menampilkan {n_tampil} dari {len(r)} tanaman."
    if len(mis_sep):
        ket_hitung += f" Termasuk {len(mis_sep)} komoditas sentra provinsi yang tidak sesuai di area ini."
    st.caption(ket_hitung + " Selisih skor yang kecil tidak bermakna.")

    judul_sentra = "🌾 Sentra provinsi, tetapi area ini tidak sesuai"
    ket_sentra = (
        "Tanaman di atas merupakan komoditas sentra di provinsi tersebut (minimal 5% dari luas atau produksi nasional "
        "menurut BPS), tetapi kondisi area ini belum memenuhi syarat kesesuaiannya. Periksa nilai Suhu, Hujan, Elevasi, "
        "dan Air. Perbedaan ini juga dapat dipengaruhi resolusi area; skor tidak diubah."
    )

    if rf.empty and mis_sep.empty:
        st.markdown('<div class="kosong">Tidak ada tanaman yang cocok dengan saringan ini.</div>', unsafe_allow_html=True)
    elif tampilan == "Tabel":
        kol_t = [c for c in ["tanaman", "skor", "Faktor pembatas"] + KET + [kk] if c in rf.columns]
        ganti = {"tanaman": "Tanaman", "skor": "Skor", "Faktor pembatas": "Faktor pembatas utama"}
        kb = [c for c in KET if c != "Drainase"]

        def tabel_grup(d, k):
            d = d.copy()
            if "ktx_persen" in d.columns:
                tanda = (d["kelas"] == "Tidak sesuai") & (d["ktx_persen"].fillna(0) >= 5)
                d["tanaman"] = np.where(tanda, "🌾 " + d["tanaman"].astype(str), d["tanaman"])
            return tabel_html(d[kol_t].rename(columns=ganti), kolom_skor="Skor",
                              warna_bar=HEX_KELAS[k], kolom_badge=kb)

        for k in [x for x in KELAS if x in kelas_pilih]:
            daftar = rf[rf["kelas"] == k]
            with st.expander(f"{SIMBOL[k]} {k} ({len(daftar)} tanaman)", expanded=k in KELAS[:2]):
                if daftar.empty:
                    st.markdown('<div class="kosong">Tidak ada.</div>', unsafe_allow_html=True)
                    continue
                st.markdown(tabel_grup(daftar, k), unsafe_allow_html=True)
                if k == "Tidak sesuai" and daftar["tanaman"].isin(mis["tanaman"]).any():
                    st.caption("🌾 = komoditas sentra provinsi (minimal 5% dari Indonesia, BPS).")

        # Sentra provinsi langsung di bawah kelas Marginal / sebelum bagian detail
        if len(mis_sep):
            with st.expander(f"{judul_sentra} ({len(mis_sep)} tanaman)", expanded=False):
                st.markdown(tabel_grup(mis_sep, "Tidak sesuai"), unsafe_allow_html=True)
                st.caption(ket_sentra)

        # Detail satu tanaman (termasuk sentra yang tidak sesuai)
        semua = pd.concat([rf, mis_sep]).drop_duplicates(subset="tanaman")
        label_kecil("Detail satu tanaman")
        pilih_t = st.selectbox("Lihat rentang dan keterangan lengkap untuk", semua["tanaman"].tolist(),
                               key="cek_detail_tanaman")
        row = semua[semua["tanaman"] == pilih_t].iloc[0]
        st.markdown(KUNCI_RENTANG + kartu_grup_html(semua[semua["tanaman"] == pilih_t], kk), unsafe_allow_html=True)
        kol_ket = [c for c in KET if c in semua.columns and pd.notna(row.get(c)) and str(row.get(c)) != ""]
        if kol_ket:
            det = pd.DataFrame({"Informasi": kol_ket, "Keterangan": [str(row[c]) for c in kol_ket]})
            st.markdown(tabel_html(det, kolom_badge=["Keterangan"]), unsafe_allow_html=True)
    else:
        st.markdown(KUNCI_RENTANG, unsafe_allow_html=True)
        for k in KELAS:
            sub = rf[rf["kelas"] == k]
            if sub.empty:
                continue
            st.markdown(judul_kelas(k, len(sub)), unsafe_allow_html=True)
            st.markdown(kartu_grup_html(sub, kk), unsafe_allow_html=True)
        if len(mis_sep):
            st.markdown(judul_kelas("Tidak sesuai", len(mis_sep), f"{judul_sentra} ({len(mis_sep)} tanaman)"),
                        unsafe_allow_html=True)
            st.markdown(kartu_grup_html(mis_sep, kk), unsafe_allow_html=True)
            st.caption(ket_sentra)

    st.caption(
        "**Suhu, hujan, dan elevasi** membandingkan nilai di pusat area dengan syarat tanaman, dan merupakan "
        "faktor yang membentuk skor. Suhu dan elevasi sebenarnya dinilai pada sekitar 15 titik di dalam sel; "
        "**bagian sel cocok** adalah persen titik yang lolos. Hujan hanya dinilai batas bawahnya. "
        "Kolom **Air** membandingkan bulan kering per tahun dengan toleransi tanaman."
    )
    st.caption(
        "**Faktor pembatas utama** adalah faktor dengan status terburuk di antara elevasi, suhu, air, hujan, dan pH. "
        "pH dan tekstur tidak memengaruhi skor, jadi pH hanya muncul bila lebih buruk daripada faktor lain."
    )
    st.caption(
        "**Cara membaca keterangan tanah** (tidak mempengaruhi skor). "
        "pH: nilai area dibandingkan dengan rentang optimum tanaman (FAO EcoCrop). Tekstur: ringan = berpasir, "
        "sedang = lempung, berat = liat; batas kelas adalah asumsi dan banyak area dekat batas. "
        "Drainase memakai ringkasan provinsi yang belum terverifikasi."
    )
    if KONTEKS in r.columns:
        st.caption(
            "**Konteks provinsi** adalah luas panen, luas tanam, atau produksi BPS di provinsi area ini (bukan di titik "
            "yang dipilih), pada tahun terbaru yang tersedia, beserta persentase dari total Indonesia. Kopi arabika dan robusta "
            "memakai total kopi. Konteks ini tidak mempengaruhi skor."
        )
    else:
        st.caption(
            "**Luas panen** adalah total seluruh Indonesia tahun 2024 (FAOSTAT), bukan luas di lokasi ini. "
            "Kopi arabika dan robusta memakai angka total kopi yang sama karena sumber tidak memisahkannya."
        )


# ------------------------------------------------------------
# TAB 2: PETA PER TANAMAN
# ------------------------------------------------------------

with tab2:

    judul_bagian(
        "Eksplorasi kesesuaian tanaman di Indonesia",
        "Pilih tanaman, saring wilayah atau kelas, lalu klik titik pada peta untuk melihat detail lokasinya di bawah peta."
    )

    with st.container(border=True):
        label_kecil("Saring")
        fc1, fc2, fc3 = st.columns([1, 1, 1.4])

        tanaman = fc1.selectbox("Pilih tanaman", daftar_tanaman, key="peta_tanaman")
        p_all = sg[sg["tanaman"] == tanaman].copy()

        opsi_prov = ["Semua provinsi"]
        if "provinsi" in p_all.columns:
            opsi_prov += sorted(p_all["provinsi"].dropna().unique().tolist())
        prov_peta = fc2.selectbox("Saring provinsi", opsi_prov, key="peta_provinsi")

        p = p_all if prov_peta == "Semua provinsi" else p_all[p_all["provinsi"] == prov_peta].copy()

        kelas_tersedia = [k for k in KELAS if k in p["kelas"].dropna().unique()]
        kelas_pilih = fc3.multiselect(
            "Tampilkan kelas kesesuaian", options=kelas_tersedia,
            default=kelas_tersedia, key="peta_kelas"
        )

        m1, m2 = st.columns([2, 1.5])
        modus = m1.radio("Gaya peta", ["Titik per kelas", "Gradasi skor", "Heatmap skor"],
                         horizontal=True, key="peta_modus")
        bentuk = m2.checkbox("Bentuk berbeda per kelas (ramah buta warna)", key="peta_bentuk",
                             disabled=(modus != "Titik per kelas"))
        bentuk = bool(bentuk) and modus == "Titik per kelas"

    p_tampil = p[p["kelas"].isin(kelas_pilih)].dropna(subset=["latitude", "longitude"]).copy()

    # Ringkasan dihitung dari seluruh area setelah saringan provinsi,
    # bukan hanya kelas yang sedang disembunyikan pada peta.
    total_grid = len(p)
    jumlah_sesuai = int(p["kelas"].isin(["Sangat sesuai", "Sesuai"]).sum())
    persen_sesuai = (jumlah_sesuai / total_grid * 100) if total_grid else 0
    skor_mean = p["skor"].mean() if total_grid else np.nan

    tampil_kartu([
        kartu_html("📍", "Total area", f"{total_grid:,}".replace(",", "."), "", "#5a9a62"),
        kartu_html("✅", "Area sesuai", f"{persen_sesuai:.1f}%", f"{jumlah_sesuai} area", "#1b7a3c"),
        kartu_html("⭐", "Skor rata-rata", f"{skor_mean:.2f}" if pd.notna(skor_mean) else "-", "", "#e0a030"),
        kartu_html("🗺️", "Area ditampilkan", f"{len(p_tampil):,}".replace(",", "."), "", "#8cc96a"),
    ])

    p_tampil["warna"] = p_tampil["kelas"].map(RGB_KELAS)
    p_tampil["skor_txt"] = p_tampil["skor"].apply(lambda v: f"{v:.2f}" if pd.notna(v) else "-")
    p_tampil["elev_txt"] = p_tampil["elevation_m"].apply(lambda v: f"{v:,.0f}" if pd.notna(v) else "-")

    # Penanda lokasi yang sedang dipilih pada bagian Detail
    id_terpilih = st.session_state.get("peta_detail_grid")
    layer_pilih = None
    if id_terpilih is not None:
        sel_p = p[p["grid_id"].astype(str) == str(id_terpilih)].dropna(subset=["latitude", "longitude"]).head(1)
        if not sel_p.empty:
            layer_pilih = pdk.Layer(
                "ScatterplotLayer", id="pilih", data=sel_p[["latitude", "longitude"]],
                get_position="[longitude, latitude]", filled=False, stroked=True,
                get_line_color=[31, 45, 31, 255], line_width_min_pixels=3, get_radius=26000,
                radius_min_pixels=10, radius_max_pixels=22, pickable=False,
            )
    zoom_awal = zoom_otomatis(p_tampil) if prov_peta != "Semua provinsi" else 3.6

    kol_peta, kol_dist = st.columns([3, 1.15])
    with kol_peta:
        if p_tampil.empty:
            st.info("Tidak ada area untuk kombinasi saringan yang dipilih.")
        else:
            muat_kol = ["grid_id", "latitude", "longitude", "kelas", "skor_txt", "elev_txt", "warna"]
            dasar = p_tampil[muat_kol + ["skor"]].copy()
            dasar["skor"] = dasar["skor"].fillna(0.0)
            if modus == "Gradasi skor":
                dasar["warna"] = dasar["skor"].apply(warna_skor)
            pick_kw = dict(pickable=True, auto_highlight=True, highlight_color=[47, 107, 58, 120])
            transparan = pdk.Layer(
                "ScatterplotLayer", id="titik", data=dasar, get_position="[longitude, latitude]",
                get_fill_color=[0, 0, 0, 8], stroked=False, get_radius=22000,
                radius_min_pixels=7, radius_max_pixels=14, **pick_kw)
            if modus == "Heatmap skor":
                # lapisan besar semi-transparan yang saling menimpa, warnanya gradasi skor
                dasar["warna_halus"] = dasar["skor"].apply(lambda v: warna_skor(v, 110))
                layers = [
                    pdk.Layer("ScatterplotLayer", id="halus", data=dasar, get_position="[longitude, latitude]",
                              get_fill_color="warna_halus", stroked=False, get_radius=65000,
                              radius_min_pixels=20, radius_max_pixels=80, pickable=False),
                    transparan,
                ]
            elif bentuk:
                dasar["warna_teks"] = dasar["kelas"].map(RGB_TEKS)
                url_atlas, peta_ikon = atlas_kelas()
                layers = [
                    pdk.Layer("ScatterplotLayer", id="halo", data=dasar, get_position="[longitude, latitude]",
                              get_fill_color=[255, 255, 255, 235], stroked=False, get_radius=22000,
                              radius_min_pixels=11, radius_max_pixels=17, pickable=False),
                    pdk.Layer("IconLayer", id="bentuk", data=dasar, get_position="[longitude, latitude]",
                              get_icon="kelas", icon_atlas="'" + url_atlas + "'", icon_mapping=peta_ikon,
                              get_size=20, size_scale=1, get_color="warna_teks", pickable=False),
                    transparan,
                ]
            else:
                layers = [pdk.Layer(
                    "ScatterplotLayer", id="titik", data=dasar, get_position="[longitude, latitude]",
                    get_fill_color="warna", get_line_color=[255, 255, 255, 230], stroked=True,
                    line_width_min_pixels=1, get_radius=22000, radius_min_pixels=4, radius_max_pixels=14,
                    **pick_kw)]
            if layer_pilih is not None:
                layers.append(layer_pilih)

            deck = pdk.Deck(
                layers=layers,
                initial_view_state=pdk.ViewState(
                    latitude=float(p_tampil["latitude"].mean()),
                    longitude=float(p_tampil["longitude"].mean()),
                    zoom=zoom_awal, min_zoom=2, max_zoom=10,
                ),
                map_provider="carto", map_style="light", tooltip=TOOLTIP,
            )
            ev = tampil_peta(deck, f"peta_tanaman_klik_{modus}_{int(bentuk)}", klik=True)
            idk = id_klik(ev, "titik")
            if idk and idk != st.session_state.get("_klik_terakhir"):
                st.session_state["_klik_terakhir"] = idk
                st.session_state["peta_detail_grid"] = idk
                st.rerun()

        legenda = legend_peta(p, bentuk, modus)
        if layer_pilih is not None:
            legenda = legenda[:-6] + ('<span class="i"><i style="background:transparent;border:3px solid #1f2d1f;'
                                      'box-shadow:none"></i>Area terpilih</span></div>')
        st.markdown(legenda, unsafe_allow_html=True)

    with kol_dist:
        st.markdown(dist_html(p), unsafe_allow_html=True)
        if not p_tampil.empty:
            kolom_peta = [
                c for c in ["provinsi", "kelas", "skor", "elevation_m", "latitude", "longitude", "grid_id"]
                if c in p_tampil.columns
            ]
            nama_t = re.sub(r"[^A-Za-z0-9]+", "_", str(tanaman)).strip("_") or "tanaman"
            st.markdown('<div style="height:.6rem"></div>', unsafe_allow_html=True)
            st.download_button(
                "⬇️ Unduh CSV peta",
                p_tampil[kolom_peta].to_csv(index=False).encode("utf-8-sig"),
                file_name=f"peta_{nama_t}.csv", mime="text/csv", key="peta_unduh",
            )

    st.caption(
        "Grafik dan ringkasan menggunakan seluruh area setelah saringan provinsi. "
        "Saringan kelas hanya mengatur titik yang terlihat pada peta."
    )

    # ---------------- Peringkat ----------------
    MIN_AREA_PROV = 5
    judul_bagian(f"Peringkat untuk {tanaman}", "Area terbaik dan provinsi paling cocok, dihitung dari skor.")
    rk1, rk2 = st.tabs(["🏅  10 area terbaik", "🏛️  Peringkat provinsi"])

    with rk1:
        opsi_r = ["Semua provinsi"] + (sorted(p_all["provinsi"].dropna().unique().tolist())
                                       if "provinsi" in p_all.columns else [])
        idx_r = opsi_r.index(prov_peta) if prov_peta in opsi_r else 0
        pv_r = st.selectbox("Provinsi", opsi_r, index=idx_r, key="rank_prov")
        dasar_r = p_all if pv_r == "Semua provinsi" else p_all[p_all["provinsi"] == pv_r]
        dasar_r = dasar_r.dropna(subset=["skor"]).copy()
        if dasar_r.empty:
            st.markdown('<div class="kosong">Belum ada data skor.</div>', unsafe_allow_html=True)
        else:
            # Skor dibulatkan 2 desimal (selisih lebih kecil tidak bermakna); skor sama = peringkat sama.
            dasar_r["_sk"] = dasar_r["skor"].round(2)
            dasar_r["_rank"] = dasar_r["_sk"].rank(method="min", ascending=False).astype(int)
            top = dasar_r.sort_values(["_sk", "elevation_m", "grid_id"], ascending=[False, True, True]).head(10)
            n_puncak = int((dasar_r["_sk"] == dasar_r["_sk"].max()).sum())
            t10 = pd.DataFrame({
                "Peringkat": [str(v) for v in top["_rank"]],
                "Provinsi": top["provinsi"].values if "provinsi" in top.columns else "-",
                "Lokasi (lintang, bujur)": [f"{a:.1f}, {b:.1f}" for a, b in zip(top["latitude"], top["longitude"])],
                "Elevasi (m)": [f"{v:,.0f}" if pd.notna(v) else "-" for v in top["elevation_m"]],
                "Suhu (°C)": [f"{v:.1f}" if pd.notna(v) else "-" for v in top["temp_mean"]] if "temp_mean" in top.columns else "-",
                "Skor": top["skor"].values,
                "Kelas": [f"{SIMBOL.get(k, '')} {k}" for k in top["kelas"]],
                "Faktor pembatas utama": top["Faktor pembatas"].values,
            })
            st.markdown(tabel_html(t10, kolom_skor="Skor", warna_bar="#5a9a62"), unsafe_allow_html=True)
            ket = (f"**Cara membaca:** setiap area dinilai dengan skor 0 sampai 1 (lihat Catatan data). Area diurutkan dari skor "
                   f"tertinggi; skor dibulatkan 2 desimal dan **skor yang sama mendapat peringkat yang sama**. "
                   f"Di antara skor yang sama, yang ditampilkan lebih dulu adalah elevasi lebih rendah (hanya urutan tampil, bukan penilaian).")
            if n_puncak > 10:
                ket += (f" Ada **{n_puncak} area** dengan skor tertinggi ({dasar_r['_sk'].max():.2f}), jadi 10 baris ini hanyalah "
                        f"sebagian dari peringkat 1. Gunakan peta atau saring provinsi untuk melihat sisanya.")
            elif n_puncak > 1:
                ket += f" Ada {n_puncak} area yang berbagi peringkat 1."
            st.caption(ket)

    with rk2:
        if "provinsi" not in p_all.columns:
            st.info("Kolom provinsi tidak tersedia.")
        else:
            urut_pv = st.radio(
                "Urutkan berdasarkan",
                ["Jumlah area sesuai (potensi luas)", "Persentase area sesuai (kualitas)", "Skor rata-rata"],
                horizontal=True, key="rank_urut_prov",
            )
            ag = (
                p_all.dropna(subset=["provinsi"]).groupby("provinsi")
                .agg(skor_rata=("skor", "mean"), jumlah=("grid_id", "count"),
                     n_sesuai=("kelas", lambda s_: int(s_.isin(["Sangat sesuai", "Sesuai"]).sum())))
                .reset_index()
            )
            ag["sesuai"] = ag["n_sesuai"] / ag["jumlah"] * 100
            kunci = {
                "Jumlah area sesuai (potensi luas)": ["n_sesuai", "sesuai", "skor_rata"],
                "Persentase area sesuai (kualitas)": ["sesuai", "n_sesuai", "skor_rata"],
                "Skor rata-rata": ["skor_rata", "n_sesuai", "sesuai"],
            }[urut_pv]
            ag = ag.sort_values(kunci, ascending=False)
            cukup = ag[ag["jumlah"] >= MIN_AREA_PROV]
            sedikit = ag[ag["jumlah"] < MIN_AREA_PROV]

            def tabel_prov(d, nomor=True):
                return pd.DataFrame({
                    "Peringkat": [str(i) for i in range(1, len(d) + 1)] if nomor else ["-"] * len(d),
                    "Provinsi": d["provinsi"].values,
                    "Area sesuai": [f"{n} dari {j}" for n, j in zip(d["n_sesuai"], d["jumlah"])],
                    "Persen sesuai": [f"{v:.0f}%" for v in d["sesuai"]],
                    "Skor rata-rata": d["skor_rata"].values,
                })

            if cukup.empty:
                st.markdown('<div class="kosong">Tidak ada provinsi dengan area yang cukup.</div>', unsafe_allow_html=True)
            else:
                st.markdown(tabel_html(tabel_prov(cukup), kolom_skor="Skor rata-rata", warna_bar="#5a9a62"),
                            unsafe_allow_html=True)
            if len(sedikit):
                st.markdown('<div style="height:1rem"></div>', unsafe_allow_html=True)
                with st.expander(f"Provinsi dengan area terlalu sedikit, tidak diberi peringkat ({len(sedikit)})"):
                    st.markdown(tabel_html(tabel_prov(sedikit, nomor=False), kolom_skor="Skor rata-rata",
                                           warna_bar="#9aa89a"), unsafe_allow_html=True)
            st.caption(
                f"**Cara membaca:** satu area = satu sel sekitar 50 km. *Area sesuai* = area berkelas Sangat sesuai atau Sesuai. "
                f"Pilihan urutan: **jumlah area sesuai** menunjukkan provinsi dengan wilayah cocok paling banyak (provinsi besar "
                f"diuntungkan), **persentase** menunjukkan seberapa besar bagian provinsi yang cocok (adil untuk provinsi kecil), "
                f"dan **skor rata-rata** memakai nilai semua area. Provinsi dengan kurang dari {MIN_AREA_PROV} area tidak diberi "
                f"peringkat karena sampelnya terlalu kecil; satu sel saja bisa membuat rata-ratanya terlihat sempurna."
            )

    # ---------------- Detail ----------------
    if not p.empty:
        judul_bagian("Detail lokasi", "Klik titik pada peta atau pilih dari daftar.")
        kolom_urut = [c for c in ["provinsi", "elevation_m", "grid_id"] if c in p.columns]
        pilihan_grid = p.sort_values(kolom_urut, ascending=True, na_position="last").copy()
        pilihan_grid["label_lokasi"] = pilihan_grid.apply(
            lambda x: (
                f"{x.get('provinsi', 'Provinsi tidak diketahui')} — {x['elevation_m']:,.0f} mdpl"
                if pd.notna(x.get("elevation_m"))
                else f"{x.get('provinsi', 'Provinsi tidak diketahui')} — elevasi tidak tersedia"
            ), axis=1
        )
        id_ke_label = dict(zip(pilihan_grid["grid_id"].astype(str), pilihan_grid["label_lokasi"]))
        grid_terpilih = st.selectbox(
            "Pilih provinsi dan elevasi untuk melihat kondisi dan skor",
            pilihan_grid["grid_id"].astype(str).tolist(),
            format_func=lambda x: id_ke_label[x], key="peta_detail_grid",
        )
        d = p[p["grid_id"].astype(str) == grid_terpilih].iloc[0]

        kelas_d = str(d.get("kelas", "-"))
        tampil_kartu([
            kartu_html("🏷️", "Kelas kesesuaian", f"{SIMBOL.get(kelas_d, '')} {kelas_d}", "", HEX_KELAS.get(kelas_d, "#5a9a62")),
            kartu_html("⭐", "Skor", f"{d['skor']:.2f}" if pd.notna(d.get("skor")) else "-", "", "#5a9a62"),
            kartu_html("⛰️", "Elevasi", f"{d['elevation_m']:,.0f} m" if pd.notna(d.get("elevation_m")) else "-", "", "#5a9a62"),
        ])
        dr1, dr2 = st.columns([1, 1.3])
        with dr1:
            st.markdown(
                '<div class="cc" style="--accent:' + HEX_KELAS.get(kelas_d, "#5a9a62") + '">'
                f'<div class="cc-f">🚧 <b>Faktor pembatas utama:</b> {_aman(d.get("Faktor pembatas", "-"))}</div>'
                + KUNCI_RENTANG + rentang_tanaman(d) + "</div>",
                unsafe_allow_html=True,
            )
        with dr2:
            kolom_detail = [
                c for c in ["provinsi", "latitude", "longitude", "Suhu", "Hujan", "Elevasi", "Air", "pH", "Tekstur", "Drainase"]
                if c in d.index and pd.notna(d[c])
            ]
            if kolom_detail:
                detail = pd.DataFrame({"Parameter": kolom_detail, "Keterangan": [str(d[c]) for c in kolom_detail]})
                st.markdown(tabel_html(detail, kolom_badge=["Keterangan"]), unsafe_allow_html=True)
            else:
                st.caption("Belum ada keterangan parameter tambahan untuk area ini.")


# ------------------------------------------------------------
# TAB BANDINGKAN: lokasi berdampingan, dan dua tanaman
# ------------------------------------------------------------

with tab4:

    judul_bagian("Bandingkan", "Bandingkan 2 sampai 3 lokasi, atau 2 sampai 3 tanaman di satu lokasi atau di peta.")
    jenis = st.radio("Yang dibandingkan", ["Beberapa lokasi", "Beberapa tanaman"], horizontal=True, key="bd_jenis")

    if jenis == "Beberapa lokasi":
        if not daftar_prov:
            st.info("Perbandingan lokasi membutuhkan kolom provinsi pada data.")
        else:
            n_lok = st.radio("Jumlah lokasi", [2, 3], horizontal=True, key="bd_n")
            kolom_lok = st.columns(n_lok)
            titik = []
            for i, c in enumerate(kolom_lok):
                with c:
                    with st.container(border=True):
                        label_kecil(f"Lokasi {chr(65 + i)}")
                        titik.append(pilih_titik(f"bd_lok{i}", None, i * 7))
                    st.markdown(profil_html(titik[i], f"Profil lokasi {chr(65 + i)}"), unsafe_allow_html=True)

            huruf = [chr(65 + i) for i in range(n_lok)]
            gabung = None
            for h, gk in zip(huruf, titik):
                ri = suit[suit["grid_id"].astype(str) == str(gk["grid_id"])][["tanaman", "skor", "kelas", "Faktor pembatas"]]
                ri = ri.rename(columns={"skor": f"Skor {h}", "kelas": f"Kelas {h}", "Faktor pembatas": f"Pembatas {h}"})
                gabung = ri if gabung is None else gabung.merge(ri, on="tanaman", how="outer")

            pilih_tan = st.multiselect("Tanaman yang dibandingkan (kosong = semua)", daftar_tanaman, key="bd_tan")
            if pilih_tan:
                gabung = gabung[gabung["tanaman"].isin(pilih_tan)]
            kol_skor = [f"Skor {h}" for h in huruf]
            gabung["Terbaik di"] = gabung[kol_skor].apply(
                lambda s: "Sama" if s.dropna().nunique() <= 1 else "Lokasi " + huruf[int(np.argmax(s.fillna(-1).values))], axis=1)
            gabung = gabung.assign(_m=gabung[kol_skor].max(axis=1)).sort_values("_m", ascending=False)
            for h in huruf:
                gabung[f"Kelas {h}"] = gabung[f"Kelas {h}"].map(lambda k: f"{SIMBOL.get(k, '')} {k}" if isinstance(k, str) else "-")
            urut_kol = ["tanaman"] + kol_skor + ["Terbaik di"] + [f"Kelas {h}" for h in huruf] + [f"Pembatas {h}" for h in huruf]
            tampil = gabung[urut_kol].rename(columns={"tanaman": "Tanaman"})
            st.markdown(tabel_html(tampil, kolom_skor=kol_skor, warna_bar="#5a9a62"), unsafe_allow_html=True)
            st.caption("Selisih skor yang kecil (di bawah 0,05) tidak bermakna.")

            for h in huruf:
                sk = gabung[[f"Skor {h}", "tanaman"]].dropna().sort_values(f"Skor {h}", ascending=False).head(3)
                if len(sk):
                    st.markdown(f"**Lokasi {h}, 3 tanaman paling sesuai:** " + ", ".join(
                        f"{t} ({v:.2f})" for t, v in zip(sk["tanaman"], sk[f"Skor {h}"])))

    else:
        n_t = st.radio("Jumlah tanaman", [2, 3], horizontal=True, key="bd_nt")
        kol_t_ = st.columns(n_t)
        tn = [
            kol_t_[i].selectbox(f"Tanaman {i + 1}", daftar_tanaman,
                                index=min(i, len(daftar_tanaman) - 1), key=f"bd_t{i + 1}")
            for i in range(n_t)
        ]
        tempat = st.radio("Dibandingkan di", ["Satu lokasi", "Peta"], horizontal=True, key="bd_tempat")
        AKSEN = ["#5a9a62", "#e0a030", "#4a8fc0"]
        AKSEN_U = ["#1b7a3c", "#c9893a", "#2f6b9a"]

        if len(set(tn)) < n_t:
            st.info(f"Pilih {n_t} tanaman yang berbeda.")
        elif tempat == "Satu lokasi":
            if not daftar_prov:
                st.info("Pilihan lokasi membutuhkan kolom provinsi pada data.")
            else:
                with st.container(border=True):
                    label_kecil("Lokasi")
                    gl = pilih_titik("bd_satu", st.columns(2))
                baris_t = [suit[(suit["grid_id"].astype(str) == str(gl["grid_id"])) & (suit["tanaman"] == t)] for t in tn]
                if any(x.empty for x in baris_t):
                    st.info("Data salah satu tanaman tidak tersedia di lokasi ini.")
                else:
                    skor_t = [float(x["skor"].iloc[0]) for x in baris_t]
                    urut_t = sorted(zip(tn, skor_t), key=lambda z: -z[1])
                    puncak = urut_t[0][1]
                    setara_t = [t for t, v in urut_t if puncak - v < 0.05]
                    if len(setara_t) > 1:
                        rinci = ", ".join(f"{t} {v:.2f}" for t, v in urut_t)
                        st.markdown(
                            f'<div class="okp">Skor {_aman(" dan ".join(setara_t))} hampir sama '
                            f'(selisih di bawah 0,05). Urutan: {_aman(rinci)}.</div>', unsafe_allow_html=True)
                    else:
                        selisih = puncak - urut_t[1][1]
                        rinci = " > ".join(f"{t} {v:.2f}" for t, v in urut_t)
                        st.markdown(
                            f'<div class="okp">🏆 <b>{_aman(urut_t[0][0])}</b> paling sesuai di lokasi ini '
                            f'(unggul {selisih:.2f} dari urutan kedua). Urutan: {_aman(rinci)}.</div>', unsafe_allow_html=True)
                    st.markdown(KUNCI_RENTANG, unsafe_allow_html=True)
                    for kol_, x in zip(st.columns(n_t), baris_t):
                        with kol_:
                            st.markdown(kartu_grup_html(x), unsafe_allow_html=True)
        else:
            opsi_b = ["Semua provinsi"] + (sorted(suit["provinsi"].dropna().unique().tolist()) if daftar_prov else [])
            pv_b = st.selectbox("Saring provinsi", opsi_b, key="bd_prov")
            pl = [sg[sg["tanaman"] == t].dropna(subset=["latitude", "longitude"]) for t in tn]
            if pv_b != "Semua provinsi":
                pl = [x[x["provinsi"] == pv_b] for x in pl]
            if any(x.empty for x in pl):
                st.info("Tidak ada area untuk saringan ini.")
            else:
                pa = pl[0]
                pusat = dict(latitude=float(pa["latitude"].mean()), longitude=float(pa["longitude"].mean()))
                zoom_b = zoom_otomatis(pa) if pv_b != "Semua provinsi" else 3.6
                for i, (kol_, nama_, pp_) in enumerate(zip(st.columns(n_t), tn, pl)):
                    with kol_:
                        label_kecil(nama_)
                        dd = pp_[["grid_id", "latitude", "longitude", "kelas", "skor", "elevation_m"]].copy()
                        dd["warna"] = dd["skor"].apply(warna_skor)
                        dd["skor_txt"] = dd["skor"].apply(lambda v: f"{v:.2f}" if pd.notna(v) else "-")
                        dd["elev_txt"] = dd["elevation_m"].apply(lambda v: f"{v:,.0f}" if pd.notna(v) else "-")
                        dd = dd.drop(columns=["skor", "elevation_m"])
                        lay = pdk.Layer(
                            "ScatterplotLayer", id="titik", data=dd, get_position="[longitude, latitude]",
                            get_fill_color="warna", get_line_color=[255, 255, 255, 230], stroked=True,
                            line_width_min_pixels=1, get_radius=22000, radius_min_pixels=3, radius_max_pixels=12,
                            pickable=True, auto_highlight=True, highlight_color=[47, 107, 58, 120],
                        )
                        tampil_peta(pdk.Deck(
                            layers=[lay],
                            initial_view_state=pdk.ViewState(zoom=zoom_b, min_zoom=2, max_zoom=10, **pusat),
                            map_provider="carto", map_style="light", tooltip=TOOLTIP), f"bd_peta{i + 1}_{n_t}")
                st.markdown('<div class="legend"><span class="t">Legenda</span><span class="i">Skor 0 <span class="grad"></span> 1</span></div>', unsafe_allow_html=True)

                # Perbandingan per area: hanya area yang punya data untuk semua tanaman terpilih
                m = pl[0][["grid_id", "skor"]].rename(columns={"skor": "s0"})
                for i in range(1, n_t):
                    m = m.merge(pl[i][["grid_id", "skor"]].rename(columns={"skor": f"s{i}"}), on="grid_id")
                S = m[[f"s{i}" for i in range(n_t)]].fillna(0).values
                if len(S):
                    tertinggi = S.max(axis=1)
                    kedua = np.sort(S, axis=1)[:, -2]
                    menang = (tertinggi - kedua) >= 0.05
                    jumlah_unggul = np.bincount(S.argmax(axis=1)[menang], minlength=n_t)
                    setara = int((~menang).sum())
                else:
                    jumlah_unggul, setara = [0] * n_t, 0
                sel_t = [x["kelas"].isin(["Sangat sesuai", "Sesuai"]).mean() * 100 for x in pl]
                kartu_b = [
                    kartu_html("⭐", f"Skor rata-rata {t}", f"{x['skor'].mean():.2f}", f"{sv:.0f}% area sesuai", AKSEN[i])
                    for i, (t, x, sv) in enumerate(zip(tn, pl, sel_t))
                ] + [
                    kartu_html("🏆", f"Area {t} paling unggul", f"{int(jumlah_unggul[i]):,}".replace(",", "."), "area", AKSEN_U[i])
                    for i, t in enumerate(tn)
                ] + [kartu_html("🤝", "Skor hampir sama", f"{setara:,}".replace(",", "."), "area", "#8cc96a")]
                tampil_kartu(kartu_b)
                st.caption(
                    "Unggul berarti skor tertinggi di area itu lebih besar sedikitnya 0,05 dari tanaman urutan kedua. "
                    "Hanya area yang punya data untuk semua tanaman terpilih yang dihitung. "
                    "Peta memakai warna yang sama untuk semua tanaman."
                )


# ------------------------------------------------------------
# TAB 3: CATATAN DATA (dipecah menjadi sub-tab)
# ------------------------------------------------------------

with tab3:

    label_kecil("Ringkasan 3 poin")
    st.markdown(
        '<div class="tiga">'
        '<div class="t"><b>1. Apa yang dinilai</b>Kecocokan medan (elevasi dan suhu, bobot 0,6) dan kecocokan air '
        '(hujan dan bulan kering, bobot 0,4), digabung menjadi skor 0 sampai 1. Tanah tidak masuk skor.</div>'
        '<div class="t"><b>2. Cara membaca kelas</b>Skor 0,8 ke atas Sangat sesuai, 0,5 sampai 0,8 Sesuai, '
        'di atas 0 sampai 0,5 Marginal (sering berarti butuh irigasi), 0 Tidak sesuai.</div>'
        '<div class="t"><b>3. Batasannya</b>Skor menggambarkan kondisi alami tanpa pengelolaan, satu area mewakili sekitar 50 km, '
        'dan bobot serta ambang kelas adalah asumsi yang belum divalidasi langsung terhadap hasil panen.</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    n1, n2, n3, n4, n5, n6 = st.tabs([
        "Cara skor", "Rumus", "Tanah dan lingkup", "Sumber dan batasan", "Validasi BPS", "Skor per tanaman",
    ])

    with n1:
        st.markdown("""
**Skor.** Skor = kecocokan medan (elevasi dan suhu) dan kecocokan air, digabung dengan rata-rata geometrik
berbobot (0,6 medan/suhu dan 0,4 air).
- *Medan:* setiap sel dinilai pada sekitar 15 titik elevasi di dalamnya, ditambah titik pusat area. Titik di luar
  batas elevasi tanaman bernilai nol. Suhu titik diperkirakan dari suhu area dengan gradien -5,03 °C per km
  (dihitung dari data iklim sendiri), lalu dinilai dengan fungsi trapesium. Rata-rata nilai titik menjadi
  kecocokan medan, dan **bagian sel cocok** adalah persen titik yang lolos. Elevasi optimum hanya ditampilkan
  sebagai keterangan.
- *Air:* nilai terkecil dari batas bawah hujan tahunan dan jumlah bulan kering per tahun, diberi lantai 0,1.
  Wilayah yang melewati batas tanaman menjadi "Marginal" dengan keterangan butuh irigasi, bukan nol.
- *Kelas:* skor 0,8 ke atas Sangat sesuai, 0,5 sampai 0,8 Sesuai, di atas 0 sampai 0,5 Marginal, 0 Tidak sesuai
  (hanya bila seluruh titik di sel berada di luar batas elevasi atau suhu tanaman).

""")

    with n2:
        judul_bagian("Rumus perhitungan skor", "Penulisan rumus dari metode yang dijelaskan di atas.")
        st.markdown(
            '<div class="kosong"><b>Catatan penting:</b> aplikasi ini tidak menghitung skor. Kolom skor dan kelas dibaca langsung '
            "dari <b>agromatch_final.parquet</b> yang dihasilkan skrip pengolahan data terpisah. Rumus di bawah disusun dari "
            "dokumentasi metode di halaman ini, bukan dari kode penghitungnya, supaya pengguna tahu mengapa skor bernilai demikian. "
            "Bentuk pasti sub-skor hujan dan bulan kering tidak tertulis di sini dan perlu dilihat di skrip pengolahan data.</div>",
            unsafe_allow_html=True,
        )

        st.markdown("**1. Suhu pada setiap titik di dalam sel** (titik ke-i dari sekitar 15 titik elevasi, ditambah titik pusat area)")
        st.latex(r"T_i = T_{grid} - 5{,}03 \times \frac{e_i - e_{grid}}{1000}")
        st.caption(
            "e_i = elevasi titik ke-i (m), e_grid = elevasi pusat area (m), T_grid = suhu rata-rata area (°C). "
            "Angka 5,03 °C per km adalah gradien yang dihitung dari data iklim sendiri."
        )

        st.markdown("**2. Nilai setiap titik** (nol bila di luar batas elevasi tanaman, selain itu dinilai dari suhunya)")
        st.latex(
            r"s_i = \begin{cases} 0 & e_i < E_{abs,min}\ \text{atau}\ e_i > E_{abs,max} \\ f_T(T_i) & \text{selain itu} \end{cases}"
        )

        st.markdown("**3. Fungsi trapesium suhu** (bentuk trapesium standar, naik dan turun secara linear)")
        st.latex(
            r"f_T(T) = \begin{cases} "
            r"0 & T \le T_{abs,min}\ \text{atau}\ T \ge T_{abs,max} \\ "
            r"\dfrac{T - T_{abs,min}}{T_{opt,min} - T_{abs,min}} & T_{abs,min} < T < T_{opt,min} \\ "
            r"1 & T_{opt,min} \le T \le T_{opt,max} \\ "
            r"\dfrac{T_{abs,max} - T}{T_{abs,max} - T_{opt,max}} & T_{opt,max} < T < T_{abs,max} "
            r"\end{cases}"
        )

        st.markdown("**4. Kecocokan medan** (rata-rata nilai seluruh titik di dalam sel)")
        st.latex(r"M = \frac{1}{n} \sum_{i=1}^{n} s_i")
        st.caption(
            "n = jumlah titik di dalam sel. Bagian sel cocok adalah persen titik yang lolos batas elevasi dan suhu (s_i lebih dari 0)."
        )

        st.markdown("**5. Kecocokan air** (nilai terkecil dari sub-skor hujan dan sub-skor bulan kering, dengan lantai 0,1)")
        st.latex(r"A = \max\big(0{,}1,\ \min(S_{hujan},\ S_{kering})\big)")
        st.caption(
            "S_hujan dinilai dari batas bawah hujan tahunan, S_kering dari jumlah bulan kering per tahun dibandingkan toleransi tanaman. "
            "Keduanya bernilai 0 sampai 1. Lantai 0,1 membuat wilayah yang melewati batas air menjadi Marginal (butuh irigasi), bukan nol."
        )

        st.markdown("**6. Skor akhir** (rata-rata geometrik berbobot)")
        st.latex(r"\text{Skor} = M^{0{,}6} \times A^{0{,}4}")

        st.markdown("**7. Kelas kesesuaian**")
        st.latex(
            r"\text{Kelas} = \begin{cases} "
            r"\text{Sangat sesuai} & \text{Skor} \ge 0{,}8 \\ "
            r"\text{Sesuai} & 0{,}5 \le \text{Skor} < 0{,}8 \\ "
            r"\text{Marginal} & 0 < \text{Skor} < 0{,}5 \\ "
            r"\text{Tidak sesuai} & \text{Skor} = 0 "
            r"\end{cases}"
        )

        st.markdown("""
**Mengapa skor bisa begitu.**
- Karena memakai rata-rata geometrik, faktor yang rendah menarik skor turun dan tidak bisa ditutup oleh faktor lain yang tinggi.
- Karena A tidak pernah di bawah 0,1, skor hanya bisa 0 bila M = 0, yaitu seluruh titik di sel berada di luar batas elevasi atau suhu tanaman.
- Contoh angka (ilustrasi, bukan data area): M = 0,8 dan A = 0,5 memberi skor 0,8^0,6 × 0,5^0,4 ≈ 0,66 (Sesuai). Rata-rata biasa akan memberi 0,68, sedikit lebih tinggi.
- Bobot 0,6 dan 0,4, ambang kelas, dan lantai 0,1 adalah asumsi, bukan hasil validasi terhadap produksi.

""")

    with n3:
        st.markdown("""
**Keterangan tanah (tidak masuk skor).**
- *pH:* SoilGrids 0-30 cm dibandingkan dengan rentang pH EcoCrop.
- *Tekstur:* kelas dari liat, pasir, dan debu SoilGrids. Batas kelas adalah asumsi, dan banyak area dekat batas.
- *Drainase:* ringkasan provinsi yang belum terverifikasi. Delapan tanaman belum punya syarat drainase tercatat.


**Lingkup.** AgroMatch menilai kesesuaian berdasarkan **agroklimat** (suhu, hujan) dan **lahan** (elevasi, tanah).
Hama, ekonomi, harga, dan pengelolaan budidaya di luar lingkup.

""")

    with n4:
        st.markdown("""
**Sumber.** Iklim harian 612 area (2016-2025), elevasi area Copernicus dan 9.999 titik elevasi untuk relief di dalam
sel, tanah SoilGrids (ISRIC) 0-30 cm, syarat suhu, hujan, dan pH tanaman dari FAO EcoCrop, batas elevasi tanaman
dari data elevasi tanaman Indonesia, luas panen FAOSTAT 2024, serta luas tanam dan produksi BPS per provinsi untuk
validasi.


**Batasan.**
- Batas elevasi per tanaman belum diverifikasi ke publikasi rujukan.
- Toleransi bulan kering: sembilan tanaman (kelapa sawit, kelapa, karet, kakao, kopi robusta, kopi arabika, teh, pisang,
  cengkeh) memakai kelas masa kering Juknis Evaluasi Lahan (batas atas kelas S1 sebagai optimum dan batas atas S3
  sebagai batas toleransi). Sembilan tanaman lain (padi, jagung, singkong, tebu, kentang, kubis, tomat, cabai, nanas)
  masih memerlukan penyesuaian ambang toleransi berdasarkan sumber literatur.
- Resolusi area sekitar 50 km. Relief di dalam sel dinilai dari sekitar 15 titik (median per area), jadi dataran
  tinggi yang sempit masih bisa terlewat, dan suhu titik hanyalah perkiraan. Titik yang berdekatan tetap bisa
  memberi hasil berbeda.
- Nilai tanah per area cocok dengan sampel 8.982 titik terpisah (korelasi 0,97-0,99). Rentang antar-area sempit
  (pH simpangan baku 0,3). Semuanya dari model global SoilGrids dan belum divalidasi di lapangan.
- Provinsi adalah provinsi dominan di area, bukan batas administratif tepat di titik.
- Konteks provinsi (luas atau produksi BPS) berlaku untuk seluruh provinsi, bukan area yang dipilih. Bagian "Perlu
  dicek" menandai tanaman yang provinsinya sentra (minimal 5% dari Indonesia) tetapi gridnya Tidak sesuai. Keduanya
  tidak mempengaruhi skor.
- Skor menggambarkan kondisi **alami tanpa pengelolaan**. Pengapuran, pemupukan, dan irigasi tidak terbaca di data.
  Padi, misalnya, dapat tumbuh di wilayah berhujan rendah dengan irigasi, dan pH rendah dapat diperbaiki dengan
  pengapuran.
- Hujan tahunan hanya dipakai batas bawahnya. Batas atas EcoCrop (misalnya jagung 1.800 mm per tahun) melampaui
  hujan hampir semua area (592 dari 612 untuk jagung dan tomat). Bahkan pada musim terkering, sekitar dua pertiga
  area untuk jagung, tomat, dan cabai tetap di atas batas atas, sehingga batas itu dinilai tidak cocok untuk
  wilayah tropis basah seperti Indonesia.
- Bobot (0,6 dan 0,4), ambang kelas, dan lantai air 0,1 adalah asumsi. Belum ada validasi langsung skor terhadap hasil
  produksi pada setiap lokasi.
- Karet dan kakao memakai rentang pH EcoCrop. Sumber Indonesia (BBSDLP) berbeda, misalnya kakao 6,0-7,0.
- Rentang suhu EcoCrop bersifat global dan cukup longgar.


**Kualitas data iklim.** Anomali iklim (4 hari-area suhu dan 30 hari-area hujan) ditandai dan tidak dihapus.
Ada 13 area dengan hujan di atas 8.000 mm per tahun (Papua tengah) yang belum bisa dipastikan nyata atau bias
sumber data, dan 10 area berelevasi 0 yang belum terbukti salah.

""")

    with n5:
        st.markdown("""
**Validasi dengan data BPS** (luas tanam atau produksi per provinsi, 2021-2024 tergantung tanaman).
- Total nasional BPS untuk padi, jagung, kentang, kubis, tomat, cabai, dan nanas sama dengan FAOSTAT (rasio 1,00).
  Perkebunan memakai satuan ribu dan cocok dengan FAOSTAT (rasio 0,93-1,04; teh 2016 sekitar 0,86).
- **kecocokan sentra** adalah bagian area di provinsi sentra yang bukan "Tidak sesuai", berbobot luas atau produksi. Ini hanya
  mendeteksi apakah skor terlalu sering mengecualikan wilayah sentra, bukan ukuran akurasi produksi dan bukan
  jaminan keberhasilan budidaya. Hasilnya hampir otomatis tinggi untuk tanaman yang cocok di sebagian besar
  Indonesia.
- *Lama* = elevasi dan suhu di titik pusat area dengan batas elevasi draf. *Baru* = titik-titik di dalam sel
  dengan batas elevasi dari data elevasi tanaman Indonesia.
- **kecocokan sentra** naik untuk kentang (0,21 menjadi 0,66), teh (0,38 menjadi 0,71), kubis (0,40 menjadi 0,65), kopi arabika
  (0,21 menjadi 0,46), karet (0,87 menjadi 0,98), kakao (0,80 menjadi 0,99), dan tebu (0,97 menjadi 1,00), serta tetap
  0,97-1,00 untuk 10 tanaman lain. Kopi robusta turun (0,95 menjadi 0,78), kemungkinan karena batas elevasi
  minimumnya (100 m) yang perlu diperiksa.
- Skor rata-rata bisa turun walau **kecocokan sentra** naik atau tetap, karena skor kini mencerminkan bagian sel yang cocok,
  bukan hanya apakah sel lolos.
- Kopi arabika dan robusta dibobot dengan luas total kopi, sehingga masing-masing tidak dapat dinilai sendiri.
- Cengkeh tidak punya data pembanding. Data singkong hanya tahun 2015. Luas perkebunan BPS adalah luas tanaman
  (termasuk yang belum menghasilkan), dan data BPS sebagian besar berhenti di 2023.

""")

        judul_bagian("Ringkasan validasi BPS (lama vs baru)")
        try:
            vb = pd.read_csv(DATA_DIR / "validasi_skor_lama_vs_baru.csv")
            nama = {
                "tanaman": "Tanaman",
                "frac_ok_lama": "Kecocokan sentra (lama)", "frac_ok_baru": "Kecocokan sentra (baru)",
                "skor_lama": "Skor lama", "skor_baru": "Skor baru",
                "bobot_prov_ok<50%_lama": "Bobot provinsi ok <50% lama (%)",
                "bobot_prov_ok<50%_baru": "Bobot provinsi ok <50% baru (%)",
                "bobot_tanpa_grid_ok_baru": "Bobot tanpa area ok baru (%)",
            }
            vb = vb[[c for c in nama if c in vb.columns]].rename(columns=nama)
            st.markdown(tabel_html(vb.round(2)), unsafe_allow_html=True)
            st.caption(
                "Kolom bobot adalah persentase bobot luas atau produksi provinsi, bukan persentase seluruh area "
                "Indonesia. Baris kopi arabika dan robusta tidak dapat dibaca sendiri-sendiri."
            )
        except Exception:
            st.info("Tabel validasi tidak tersedia: file validasi_skor_lama_vs_baru.csv tidak ada di folder aplikasi.")

    with n6:
        ringkas_skor = (
            suit.groupby("tanaman")["skor"]
            .agg(["mean", "max"]).round(2)
            .rename(columns={"mean": "Skor rata-rata", "max": "Skor tertinggi"})
            .reset_index().rename(columns={"tanaman": "Tanaman"})
        )
        judul_bagian("Skor per tanaman")
        st.markdown(tabel_html(ringkas_skor), unsafe_allow_html=True)
        st.markdown("""
**Data yang dievaluasi dan tidak dipakai.**
- *Pupuk (FAOSTAT):* hanya total nasional per nutrien, bukan per tanaman atau lokasi. Data 2023-2024 diduga
  carry-forward, dan seri penggunaan P2O5 turun sekitar 50% pada 2019 yang menunjukkan perubahan metode.
- *Kaggle Crop Recommendation:* nilainya dibangkitkan seragam dalam rentang (bukan data lapangan), berbasis data India,
  tidak ada lokasi atau sumber yang jelas, dan hanya 6 dari 18 tanaman AgroMatch ada di dalamnya. Rentang suhu dan
  pH-nya tidak bertentangan dengan EcoCrop untuk tanaman yang beririsan.
""")

st.markdown(
    '<div class="foot">Gunakan hasil ini sebagai bahan pertimbangan awal. '
    "Kondisi lapangan dan pengelolaan budidaya tetap perlu diperhatikan.</div>",
    unsafe_allow_html=True,
)
