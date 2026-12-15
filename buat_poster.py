"""Membuat poster A3 (data story) dari data dan insight yang sama dengan dashboard.

Jalankan : python buat_poster.py
Hasil    : poster/poster.html (bisa dibuka di browser), poster/poster.pdf (A3, untuk cetak), poster/poster.png
Butuh    : pip install playwright  lalu  playwright install chromium   (sekali saja)

Semua angka, grafik, dan kalimat insight dihitung ulang dari data/data_bangunan.xlsx,
jadi setelah data dibekukan cukup jalankan ulang skrip ini.
Penyesuaian grafik khusus poster (posisi label, legenda) dilakukan di sini, sehingga grafik dashboard tidak berubah.
"""
import base64
import html
import re
import sys
from pathlib import Path

import plotly.offline as po
from plotly.colors import sample_colorscale
from shapely.geometry import shape
from shapely.ops import polylabel

import grafik as g
import insight as ins

BASE = Path(__file__).parent
OUT = BASE / "poster"
esc = html.escape
PAPER, RULE, CRIMSON, MAROON, INK, MUTED = "#FFFFFF", "#DCCFC2", "#A31239", "#6B0B26", "#2A1418", "#76645F"
GRID_LINE = "#ECE6E1"

# Sumber fakta di luar data survei (ditampilkan di poster). Jangan menambah klaim tanpa sumber.
MASALAH = ("Tahun 2024 ada <b>135 titik kebakaran permukiman</b> di Banjarmasin. Menurut DPKP, rumah kayu "
           "di permukiman padat membuat api cepat membesar (ANTARA, 2025).")  # HTML
LABEL_ATAS = "Survei lapangan"
IDENTITAS = "Muhammad Nafis Putra · 2410817210021 · Visualisasi Data 2026"

# Ukuran (px pada halaman 1123 x 1587). Lebar grafik dihitung dari lebar kolom agar tidak ada yang meluber.
LEBAR = 1123 - 2 * 38          # lebar isi halaman
JARAK = 14                     # jarak antarkolom
KOL3 = (LEBAR - 2 * JARAK) // 3 - 2 - 24   # lebar dalam kartu insight (dikurangi border dan padding)
KOL2 = (LEBAR - JARAK) // 2 - 2 - 24       # lebar dalam panel baris kedua
KIRI = 600                                 # lebar panel peta
KANAN = LEBAR - JARAK - KIRI - 36          # lebar dalam kartu insight utama


def b64(p):
    return base64.b64encode(Path(p).read_bytes()).decode()


def font_face():
    css = []
    for fam, file in (("Bitter", "bitter"), ("Source Sans 3", "source-sans-3")):
        for w in (400, 600, 700):
            f = BASE / "assets" / "fonts" / f"{file}-latin-{w}-normal.woff2"
            if f.exists():
                css.append(f"@font-face{{font-family:'{fam}';font-weight:{w};src:url(data:font/woff2;base64,{b64(f)}) format('woff2');}}")
    return "\n".join(css)


def plot(fig, w, h):
    """Figure plotly -> div statis berukuran tetap (px)."""
    if fig is None:
        return f'<div style="width:{w}px;height:{h}px"></div>'
    fig.update_layout(width=w, height=h, autosize=False)
    return fig.to_html(full_html=False, include_plotlyjs=False, config={"staticPlot": True, "displayModeBar": False})


# ---------------- grafik versi poster ----------------
def peta_poster(d, fs):
    """Peta rusak & masih dihuni; label ditaruh di titik terdalam tiap zona agar tidak terpotong batas."""
    fig = g.g3_peta(d, "rd", "Rusak dan masih dihuni", fs=fs, colorbar=False)
    gj, _ = g.muat_geo()
    titik = {}
    for ft in gj["features"]:
        geom = shape(ft["geometry"])
        if geom.geom_type == "MultiPolygon":
            geom = max(geom.geoms, key=lambda p: p.area)
        p = polylabel(geom, tolerance=1e-4)
        titik[g.short(ft["properties"]["Kecamatan"])] = (p.x, p.y)
    for a in fig.layout.annotations:
        m = re.match(r"<b>(.*?)</b>", a.text or "")
        if m and m.group(1) in titik:
            a.x, a.y = titik[m.group(1)]
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0))
    return fig


def peringkat(d):
    """Daftar batang kecil di samping peta: urutan kecamatan menurut % rusak & masih dihuni."""
    nilai = {k: v for k, v in g.nilai_peta(d, "rd").items() if v[0] == v[0]}   # buang NaN
    if not nilai:
        return ""
    zmax = max(max(v for v, _ in nilai.values()), 1)
    baris = []
    for k, (v, n) in sorted(nilai.items(), key=lambda kv: -kv[1][0]):
        warna = sample_colorscale(g.SKALA_PETA, [min(v / zmax, 1)])[0]
        baris.append(f'<div class="rk"><div class="rn"><b>{esc(g.short(k))} <em>n={n}{g.kecil(n)}</em></b><span>{g.fmt(v)}</span></div>'
                     f'<div class="rb"><i style="width:{v / zmax * 100:.0f}%;background:{warna}"></i></div></div>')
    return ('<div class="rank"><div class="rh">Urutan kecamatan</div>'
            '<div class="rsub">% rusak & masih dihuni</div>' + "".join(baris) + "</div>")


def garis_poster(d, fs):
    """Grafik garis lingkungan: legenda satu baris, angka sumbu y diganti label titik, label tidak bertumpuk."""
    fig = g.g7_garis(d, fs=fs, ringkas=True)
    if fig is None:
        return None
    fig.update_layout(legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0.5, xanchor="center",
                                  font=dict(size=fs - 1), itemwidth=30, tracegroupgap=0),
                      yaxis=dict(showticklabels=False, range=[-16, 114], zeroline=False),
                      xaxis=dict(tickfont=dict(size=fs - 1)),
                      margin=dict(l=24, r=24, t=26, b=4))
    fig.update_traces(cliponaxis=False, marker=dict(size=8), line=dict(width=2.5))
    for t in fig.data:   # "Lingk. baik" -> "Baik", judul legenda "Lingkungan:" agar muat satu baris
        t.name = t.name.replace("Lingk. ", "").capitalize()
    fig.update_layout(legend_title_text="Lingkungan:")
    return fig


def waffle_jenis_poster(d, fs):
    fig = g.g6_waffle_jenis(d, fs=fs)
    if fig is not None:
        fig.update_layout(legend=dict(font=dict(size=fs - 1), entrywidth=0, itemwidth=30))
    return fig


def bar_poster(d, fs):
    fig = g.g2_bar_kecamatan(d, fs=fs)
    fig.update_layout(yaxis=dict(title=None, showticklabels=False), margin=dict(l=4, r=4, t=30, b=4),
                      legend=dict(y=1.0, yanchor="bottom", x=1, xanchor="right"))
    return fig


# ---------------- kalimat pendukung kartu (menambah informasi, tidak mengulang angka besar) ----------------
def ket_lingkungan(r):
    return "Sampah dan genangan bisa menjadi sarang nyamuk."


def ket_kosong(d, r):
    kos, huni = d[d[g.HUNI] == "Kosong"], d[d[g.HUNI].isin(g.MASIH_DIHUNI)]
    rk, rh = kos[kos[g.JENIS] == "Rumah"], huni[huni[g.JENIS] == "Rumah"]
    if kos.empty or rk.empty or rh.empty:
        return r["pendek"]
    prk, prh = g.pct(rk[g.FISIK] == "Rusak"), g.pct(rh[g.FISIK] == "Rusak")
    mirip = ", hampir sama" if abs(prk - prh) < ins.BEDA_TIPIS else ""
    return (f"Sebab {g.fmt(g.pct(kos[g.JENIS] == 'Ruko'))} bangunan kosong adalah ruko. "
            f"Pada rumah saja{mirip}: {g.fmt(prk)} vs {g.fmt(prh)}.")


# ---------------- ilustrasi rumah Banjar (Bubungan Tinggi), tampak depan ----------------
def rumah_banjar(w, badan, atap="#3B2622", gelap="#2A1418", hias="#F5EEE4", garis=None, air=False):
    """SVG rumah Banjar Bubungan Tinggi: rumah panggung, atap tengah sangat curam, dua anjung, tangga di depan.
    Isi warna (badan = dinding) dipakai untuk data; garis=warna -> versi garis saja (tanpa isi) untuk hiasan."""
    if garis:
        f = dict(badan="none", atap="none", gelap="none", hias="none")
        s = f'stroke="{garis}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"'
    else:
        f = dict(badan=badan, atap=atap, gelap=gelap, hias=hias)
        s = 'stroke="none"'
    tiang = "".join(f'<rect x="{x}" y="80" width="3" height="16" fill="{f["gelap"]}" {s}/>' for x in (12, 28, 44, 73, 89, 105))
    anak = "".join(f'<line x1="{51 - i}" y1="{84 + i * 3.4}" x2="{69 + i}" y2="{84 + i * 3.4}" stroke="{garis or gelap}" stroke-width="1.4"/>'
                   for i in range(4))
    gelombang = (f'<path d="M0 99 q7.5 -3 15 0 t15 0 t15 0 t15 0 t15 0 t15 0 t15 0 t15 0" fill="none" '
                 f'stroke="{garis or "#6E9CB8"}" stroke-width="1.6"/>') if air else ""
    tinggi = 104 if air else 100
    return (f'<svg viewBox="0 -6 120 {tinggi + 6}" width="{w}" height="{w * (tinggi + 6) / 120:.0f}" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
            f'{tiang}'
            f'<rect x="6" y="76" width="108" height="5" fill="{f["gelap"]}" {s}/>'                         # lantai panggung
            f'<rect x="10" y="60" width="26" height="16" fill="{f["badan"]}" {s}/>'                       # anjung kiri
            f'<rect x="84" y="60" width="26" height="16" fill="{f["badan"]}" {s}/>'                       # anjung kanan
            f'<polygon points="5,61 41,61 23,45" fill="{f["atap"]}" {s}/>'
            f'<polygon points="79,61 115,61 97,45" fill="{f["atap"]}" {s}/>'
            f'<polygon points="30,53 90,53 60,2" fill="{f["atap"]}" {s}/>'                               # bubungan tinggi
            f'<polygon points="45,45 75,45 60,17" fill="none" stroke="{garis or hias}" stroke-width="1.3" opacity=".8"/>'  # tawing layar
            f'<line x1="60" y1="2" x2="53" y2="-5" stroke="{garis or atap}" stroke-width="2"/>'           # hiasan puncak (jamang)
            f'<line x1="60" y1="2" x2="67" y2="-5" stroke="{garis or atap}" stroke-width="2"/>'
            f'<rect x="34" y="56" width="52" height="20" fill="{f["badan"]}" {s}/>'                       # badan rumah
            f'<polygon points="26,59 94,59 87,49 33,49" fill="{f["atap"]}" {s}/>'                         # atap sindang langit
            f'<line x1="33" y1="49" x2="87" y2="49" stroke="{garis or hias}" stroke-width="1" opacity=".55"/>'
            f'<rect x="54" y="62" width="12" height="14" fill="{f["gelap"]}" {s}/>'                       # pintu
            f'<rect x="40" y="63" width="7" height="8" fill="{f["gelap"]}" {s}/><rect x="73" y="63" width="7" height="8" fill="{f["gelap"]}" {s}/>'
            f'<rect x="19" y="64" width="8" height="7" fill="{f["gelap"]}" {s}/><rect x="93" y="64" width="8" height="7" fill="{f["gelap"]}" {s}/>'
            f'<polygon points="54,81 66,81 71,96 49,96" fill="{f["badan"]}" {s} opacity=".9"/>{anak}'    # tangga
            f'{gelombang}</svg>')


def bekantan(nama, tinggi):
    """Ilustrasi bekantan (Nasalis larvatus), maskot Kalimantan Selatan. Gambar dibuat dengan Figma AI,
    latarnya dibuang (assets/bekantan/*.png). Hiasan saja, bukan data."""
    return (f'<img src="data:image/png;base64,{b64(BASE / "assets" / "bekantan" / f"{nama}.png")}" '
            f'style="height:{tinggi}px;width:auto;display:block" alt="">')

# --- Hiasan tepi kiri-kanan: sungai dan ikon khas Banjarmasin (garis tipis, bukan data) ---
IKON_BANJAR = {   # kotak 30 x 30, garis saja
    "rumah": "M4 17 L15 3 L26 17 M8 13 V22 H22 V13 M2 22 H28 M6 22 V27 M15 22 V27 M24 22 V27 M13 22 V17 H17 V22",
    "jukung": "M2 21 Q15 28 28 21 M4 21 H26 M10 13 L15 9 L20 13 Z M13 13 V21 M17 13 V21 M21 19 L27 10 "
              "M5 19 a1.6 1.6 0 1 0 3.2 0 a1.6 1.6 0 1 0 -3.2 0",
    "menara": "M11 28 V13 H19 V28 M11 17 H19 M11 21 H19 M11 25 H19 M8 13 L15 2 L22 13 M14 28 V25 H16 V28",
    "masjid": "M5 28 V19 H21 V28 M5 19 Q13 6 21 19 M13 9 V6 M25 28 V9 M23.5 9 H26.5 M25 9 L25 5 M9 28 V23 H12 V28 M14 28 V23 H17 V28",
    "kelotok": "M2 21 H28 L25 26 H5 Z M8 21 V14 H20 V21 M6 14 H22 M11 17 H13 M15 17 H17 M24 21 V16",
    "sasirangan": "M15 3 L25 15 L15 27 L5 15 Z M15 9 L20 15 L15 21 L10 15 Z M5 15 H2 M25 15 H28",
}


def pinggir(sisi):
    """Satu kolom hiasan di tepi kiri/kanan: garis sungai berkelok dengan ikon Banjarmasin di sepanjangnya."""
    tinggi, lebar, uk = 1587, 38, 24
    cx = 23 if sisi == "kiri" else lebar - 23   # ikon 11-35 px dari tepi kertas: aman dari batas cetak printer
    urutan = list(IKON_BANJAR)
    if sisi == "kanan":
        urutan = urutan[3:] + urutan[:3]          # urutan digeser agar kiri dan kanan tidak kembar
    ys = list(range(70, tinggi - 60, 104))
    # sungai: kelok halus dari atas ke bawah, putus di belakang tiap ikon
    sungai = []
    for i in range(len(ys) - 1):
        a, b = ys[i] + uk / 2 + 8, ys[i + 1] - uk / 2 - 8
        m, arah = (a + b) / 2, (6 if i % 2 else -6)
        sungai.append(f'<path d="M{cx} {a:.0f} Q{cx + arah} {(a + m) / 2:.0f} {cx} {m:.0f} T{cx} {b:.0f}"/>')
    ikon = "".join(
        f'<g transform="translate({cx - uk / 2:.1f},{y - uk / 2:.1f}) scale({uk / 30:.3f})"><path d="{IKON_BANJAR[urutan[i % len(urutan)]]}"/></g>'
        for i, y in enumerate(ys))
    return (f'<svg class="pinggir {sisi}" width="{lebar}" height="{tinggi}" viewBox="0 0 {lebar} {tinggi}" '
            f'xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
            f'<g fill="none" stroke="#6E9CB8" stroke-width="1.4" stroke-linecap="round" opacity=".55">{"".join(sungai)}</g>'
            f'<g fill="none" stroke="{MAROON}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" opacity=".5">{ikon}</g></svg>')

def piktogram_kayu(d):
    """Dari setiap 4 bangunan rusak yang masih dihuni, berapa yang berdinding kayu/papan (dibulatkan ke 1/4)."""
    b = d[d[g.BAHAN].isin([g.KAYU, g.BATA])]
    rd = b[(b[g.FISIK] == "Rusak") & b[g.HUNI].isin(g.MASIH_DIHUNI)]
    if rd.empty:
        return ""
    n_kayu = int((rd[g.BAHAN] == g.KAYU).sum())
    on = round(n_kayu / len(rd) * 4)
    rumah = "".join(rumah_banjar(60, g.C_KAYU if i < on else g.C_BATA) for i in range(4))
    return (f'<div class="pikto"><div class="pt">Dari setiap 4 bangunan rusak<br>yang masih dihuni</div>'
            f'<div class="rumah4">{rumah}</div>'
            f'<div class="pl"><span style="--c:{g.C_KAYU}">kayu/papan ({n_kayu})</span>'
            f'<span style="--c:{g.C_BATA}">batu bata ({len(rd) - n_kayu})</span></div></div>')


def sorot_hook(hook):
    """Judul dengan bagian kunci diberi warna (angka dan bahan), teks tetap dari insight."""
    t = esc(hook)
    t = re.sub(r"(\d+ dari \d+)", r"<em>\1</em>", t, count=1)
    return t.replace("kayu/papan", "<em>kayu/papan</em>", 1)


def ket_komposisi(d):
    per = {g.short(k): g.pct(d.loc[d[g.KEC] == k, g.FISIK] == "Baik") for k in g.kecamatan(d)}
    if len(per) < 2:
        return ""
    hi, lo = max(per, key=per.get), min(per, key=per.get)
    return f"Bangunan baik tertinggi di <b>{esc(hi)} ({g.fmt(per[hi])})</b>, terendah di <b>{esc(lo)} ({g.fmt(per[lo])})</b>."


def ket_bar(d):
    kos = [g.pct(d.loc[d[g.KEC] == k, g.HUNI] == "Kosong") for k in g.kecamatan(d)]
    rus = [g.pct(d.loc[d[g.KEC] == k, g.FISIK] == "Rusak") for k in g.kecamatan(d)]
    if len(kos) < 2:
        return ""
    rentang = lambda v: f"{min(v):.0f}–{max(v):.0f}%"
    if max(kos) - min(kos) < ins.BEDA_TIPIS <= max(rus) - min(rus):
        return f"Kosong merata (<b>{rentang(kos)}</b>), rusak lebih bervariasi (<b>{rentang(rus)}</b>)."
    return f"Kosong <b>{rentang(kos)}</b>, rusak <b>{rentang(rus)}</b> per kecamatan."


def ket_ruko(d):
    ruko, rumah = d[d[g.JENIS] == "Ruko"], d[d[g.JENIS] == "Rumah"]
    rk = ruko[ruko[g.HUNI] == "Kosong"]
    if ruko.empty or rumah.empty or rk.empty:
        return ""
    return (f"Ruko kosong {g.fmt(g.pct(ruko[g.HUNI] == 'Kosong'))}, rumah {g.fmt(g.pct(rumah[g.HUNI] == 'Kosong'))}. "
            f"{g.fmt(g.pct(rk[g.FISIK] == 'Baik'))} ruko kosong masih baik.")


def ket_utama(d):
    """Pembanding insight utama, versi ringkas poster."""
    b = d[d[g.BAHAN].isin([g.KAYU, g.BATA])]
    kayu, bata = b[b[g.BAHAN] == g.KAYU], b[b[g.BAHAN] == g.BATA]
    pk, pb = g.pct(kayu[g.FISIK] == "Rusak"), g.pct(bata[g.FISIK] == "Rusak")
    kali = f" ({pk / pb:.1f}×)".replace(".", ",") if pb else ""
    return f"Padahal hanya {g.fmt(g.pct(b[g.BAHAN] == g.KAYU))} bangunan berdinding kayu. Kayu rusak {g.fmt(pk)}, bata {g.fmt(pb)}{kali}."


def susun(d):
    k = g.kpi(d)
    daftar = ins.hitung_semua(d)
    by = {r["grafik"]: r for r in daftar}
    utama = next((r for r in daftar if r.get("utama")), None)
    if utama is None or any(n not in by for n in (3, 4, 6, 7)):
        sys.exit("Insight belum lengkap pada data ini; poster tidak dibuat.")
    FS = 14  # huruf dasar grafik di poster
    TINGGI_KARTU = 198

    def kartu(r, ket, fig_html, judul_grafik, hias=""):
        return (f'<div class="card{" ada-bek" if hias else ""}"><div class="band"></div>{hias}<div class="cb">'
                f'<div class="idx">{esc(r["jenis"])}</div><div class="num">{esc(r["angka"])}</div>'
                f'<div class="jd">{esc(r["judul"])}</div><div class="txt">{esc(ket)}</div>'
                f'<div class="gt">{judul_grafik}</div>{fig_html}</div></div>')

    wilayah = re.search(r"dari (.+?)\.?$", by[3]["sekarang_apa"])
    rek = ["Periksa dan sosialisasikan pencegahan kebakaran di bangunan kayu rusak yang dihuni.",
           f"Mulai pemeriksaan kelayakan dari {wilayah.group(1) if wilayah else 'kecamatan tertinggi'}.",
           "Kerja bakti dan cek jentik di sekitar bangunan rusak.",
           "Pisahkan rumah dan ruko saat membaca data bangunan kosong."]
    # detail insight utama: kalimat pembanding saja (tanpa mengulang angka besar), tanpa kurung ganda
    detail_utama = ket_utama(d)
    hook = utama["pendek"].split(", padahal")[0]
    strip = b64(BASE / "assets" / "strip.png")
    maroon = b64(BASE / "assets" / "maroon.jpg")

    return f"""<!doctype html><html lang="id"><head><meta charset="utf-8">
<title>Poster A3 - Bangunan Banjarmasin</title>
<script>{po.get_plotlyjs()}</script>
<style>
{font_face()}
@page {{ size: 297mm 420mm; margin: 0; }}
* {{ box-sizing:border-box; }}
html, body {{ margin:0; padding:0; background:#ddd; }}
body {{ font-family:'Source Sans 3', Arial, sans-serif; color:{INK}; -webkit-print-color-adjust:exact; print-color-adjust:exact; }}
.page {{ position:relative; width:1123px; height:1587px; background:{PAPER}; padding:32px 38px 24px; margin:0 auto; overflow:hidden;
         display:flex; flex-direction:column; gap:8px; }}
.page > * {{ flex:none; }}
.hdr {{ display:grid; grid-template-columns:minmax(0,1fr) 372px; min-height:170px; position:relative; }}
.hdr:after {{ content:""; position:absolute; left:0; right:0; bottom:0; height:12px; background:url(data:image/png;base64,{strip}) repeat-x left center/auto 100%; }}
.hl {{ position:relative; background:url(data:image/jpeg;base64,{maroon}) center/cover; color:white; padding:16px 30px 26px; display:flex; flex-direction:column; justify-content:center; }}
.hr {{ background:url(data:image/jpeg;base64,{b64(BASE / 'assets' / 'banner.jpg')}) center/cover; display:flex; align-items:center; justify-content:center; gap:6px; padding:12px 6px 22px 12px; }}
.pikto {{ background:rgba(255,255,255,.96); padding:9px 12px 8px; box-shadow:0 3px 10px rgba(40,0,10,.35); border-top:3px solid {MAROON}; }}
.pt {{ font-size:13.5px; line-height:1.2; font-weight:700; color:{INK}; text-align:center; letter-spacing:.01em; }}
.rumah4 {{ display:flex; gap:4px; justify-content:center; margin:3px 0 1px; }}
.pl {{ display:flex; gap:14px; justify-content:center; font-size:13px; font-weight:600; color:{INK}; }}
.pl span:before {{ content:""; display:inline-block; width:9px; height:9px; margin-right:5px; background:var(--c); }}
.over {{ font-size:13px; letter-spacing:.16em; text-transform:uppercase; color:#F2B7C3; font-weight:700; }}
.hook {{ font-family:Bitter, Georgia, serif; font-weight:700; font-size:35px; line-height:1.12; margin:8px 0 10px; letter-spacing:-.01em; }}
.hook em {{ font-style:normal; color:#F6C58F; }}
.sub {{ font-size:17px; color:#F6DCE2; font-weight:600; }}
.band2 {{ display:grid; grid-template-columns:minmax(0,1fr) 470px; gap:28px; align-items:center; border-bottom:1px solid {RULE}; padding-bottom:12px; }}
.lab {{ font-size:12px; letter-spacing:.14em; text-transform:uppercase; font-weight:700; color:{CRIMSON}; }}
.masalah p {{ margin:4px 0 0; font-size:16px; line-height:1.42; }} .masalah b {{ color:{CRIMSON}; }}
.kpis {{ display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); border-top:2px solid {INK}; }}
.kpi {{ padding:8px 10px 2px; border-right:1px solid {RULE}; }} .kpi:last-child {{ border-right:0; }}
.kpi .v {{ font-family:Bitter, Georgia, serif; font-weight:700; font-size:33px; line-height:1.05; }}
.kpi .l {{ font-size:13.5px; font-weight:600; white-space:nowrap; }} .kpi .l i {{ display:inline-block; width:9px; height:9px; margin-right:6px; }}
.main {{ display:grid; grid-template-columns:{KIRI}px minmax(0,1fr); gap:{JARAK}px; }}
.panel {{ background:white; border:1px solid {RULE}; padding:12px 12px 10px; min-width:0; }}
.ptitle {{ font-family:Bitter, Georgia, serif; font-weight:700; font-size:20px; line-height:1.2; }}
.ptitle.s {{ font-size:18px; }}
.take {{ font-size:14px; font-weight:600; color:{INK}; margin:2px 0 0; line-height:1.3; }} .take b {{ color:{CRIMSON}; }}
.pnote {{ font-size:14px; color:{MUTED}; margin:3px 0 4px; line-height:1.35; }}
.peta {{ display:grid; grid-template-columns:372px minmax(0,1fr); gap:12px; align-items:center; }}
.rank {{ border-left:1px solid {RULE}; padding-left:14px; }}
.rh {{ font-size:12px; letter-spacing:.12em; text-transform:uppercase; font-weight:700; color:{CRIMSON}; }}
.rsub {{ font-size:12.5px; color:{MUTED}; margin:1px 0 8px; }}
.rk {{ margin-bottom:14px; }}
.rn {{ display:flex; justify-content:space-between; font-size:14.5px; }}
.rn span {{ font-family:Bitter, Georgia, serif; font-weight:700; }}
.rb {{ height:10px; background:#F1EDEA; margin:3px 0 1px; }} .rb i {{ display:block; height:100%; }}
.rn em {{ font-style:normal; font-weight:400; font-size:12px; color:{MUTED}; margin-left:4px; }}
.uta {{ background:url(data:image/jpeg;base64,{maroon}) center/cover; color:white; padding:14px 18px 14px; display:flex; flex-direction:column; min-width:0; }}
.uta .lab {{ color:#F2B7C3; }}
.uta .num {{ font-family:Bitter, Georgia, serif; font-weight:700; font-size:62px; line-height:1; margin:6px 0 6px; }}
.uta .jd {{ font-size:19px; font-weight:700; line-height:1.25; }}
.uta .txt {{ font-size:14.5px; line-height:1.4; color:#FBE9ED; margin:6px 0 10px; }}
.uta .fig {{ background:white; padding:6px 6px 0; margin-top:auto; }}
.uta .gt {{ color:{INK}; font-size:13px; font-weight:700; padding:0 4px 2px; margin:0; }}
.row2 {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:{JARAK}px; }}
.row3 {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:{JARAK}px; }}
.card {{ background:white; border:1px solid {RULE}; display:flex; flex-direction:column; min-width:0; }}
.card .band {{ height:11px; background:url(data:image/png;base64,{strip}) repeat-x left center/auto 100%; }}
.cb {{ padding:10px 12px 6px; display:flex; flex-direction:column; flex:1; }}
.idx {{ font-size:11.5px; letter-spacing:.13em; text-transform:uppercase; font-weight:700; color:{CRIMSON}; }}
.num {{ font-family:Bitter, Georgia, serif; font-weight:700; font-size:34px; line-height:1.05; margin-top:3px; }}
.jd {{ font-size:15px; font-weight:700; line-height:1.25; min-height:38px; }}
.txt {{ font-size:14.5px; line-height:1.36; margin-top:4px; color:#4A3A3A; }}
.gt {{ font-size:13px; color:{MUTED}; font-weight:600; margin-top:auto; padding-top:6px; border-top:1px solid {GRID_LINE}; }}
.rek {{ background:url(data:image/jpeg;base64,{maroon}) center/cover; color:white; padding:10px 22px; display:grid;
        grid-template-columns:196px minmax(0,1fr); gap:16px; align-items:center; }}
.rek .h {{ font-family:Bitter, Georgia, serif; font-weight:700; font-size:21px; line-height:1.15; display:flex; align-items:center; gap:10px; }}
.rek .h svg {{ flex:none; display:block; }}
.rek ol {{ list-style:none; counter-reset:n; margin:0; padding:0; display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px 22px; align-items:start; }}
.rek li {{ counter-increment:n; display:flex; gap:10px; font-size:14.5px; line-height:1.33; color:#FBE9ED; }}
.rek li:before {{ content:counter(n); flex:none; width:16px; font-family:Bitter, Georgia, serif; font-weight:700; font-size:21px; color:#F2B7C3; line-height:1; }}
.bek {{ position:absolute; pointer-events:none; line-height:0; }}
.bek-kanan {{ flex:none; line-height:0; align-self:flex-start; margin:-12px 4px 0 2px; transform:scaleX(-1); filter:drop-shadow(0 4px 5px rgba(30,0,8,.45)); }} .card {{ position:relative; }} .bek-kartu {{ right:10px; top:9px; }} .bek-duduk {{ top:14px; }}
.ada-bek .num, .ada-bek .jd {{ padding-right:60px; }} .peta {{ position:relative; }}
.pinggir {{ position:absolute; top:0; pointer-events:none; }} .pinggir.kiri {{ left:0; }} .pinggir.kanan {{ right:0; }}
.foot {{ display:flex; justify-content:space-between; gap:20px; font-size:12px; color:{MUTED}; line-height:1.35; border-top:1px solid {RULE}; padding-top:6px; margin-top:auto; }}
@media print {{ html, body {{ background:none; }} .page {{ margin:0; }} }}
</style></head><body><div class="page">
{pinggir("kiri")}{pinggir("kanan")}

<div class="hdr"><div class="hl">
  <div class="over">{LABEL_ATAS} · {k['n']} bangunan · {k['n_kec']} kecamatan</div>
  <div class="hook">{sorot_hook(hook)}.</div>
  <div class="sub">Kondisi Fisik dan Status Hunian Bangunan di Kota Banjarmasin</div>
</div><div class="hr">{piktogram_kayu(d)}<div class="bek-kanan">{bekantan("gelantung", 150)}</div></div></div>

<div class="band2">
  <div class="masalah"><div class="lab">Masalah</div><p>{MASALAH}</p></div>
  <div class="kpis">
    <div class="kpi"><div class="v">{k['n']}</div><div class="l"><i style="background:{CRIMSON}"></i>bangunan</div></div>
    <div class="kpi"><div class="v">{g.fmt(k['rusak'])}</div><div class="l"><i style="background:{g.C_KONDISI['Rusak']}"></i>rusak</div></div>
    <div class="kpi"><div class="v">{g.fmt(k['rd'])}</div><div class="l"><i style="background:{MAROON}"></i>rusak &amp; dihuni</div></div>
    <div class="kpi"><div class="v">{g.fmt(k['kayu'])}</div><div class="l"><i style="background:{g.C_KAYU}"></i>dinding kayu</div></div>
  </div>
</div>

<div class="main">
  <div class="panel">
    <div class="ptitle">Di mana bangunan rusak masih ditempati?</div>
    <div class="pnote">{esc(by[3]['pendek'].split('. ', 1)[-1])} Zona perkiraan, bukan batas resmi.</div>
    <div class="peta">{plot(peta_poster(d, FS + 1), 372, 364)}{peringkat(d)}</div>
  </div>
  <div class="uta">
    <div class="lab">Insight utama</div>
    <div class="num">{esc(utama['angka'])}</div>
    <div class="jd">{esc(utama['judul'])}</div>
    <div class="txt">{esc(detail_utama)}</div>
    <div class="fig"><div class="gt">% rusak menurut bahan dinding</div>
      {plot(g.g5_balon(d, fs=FS, maks=30, luar=True), KANAN - 12, 194)}</div>
  </div>
</div>

<div class="row2">
  <div class="panel"><div class="ptitle s">Komposisi kondisi fisik per kecamatan</div><div class="take">{ket_komposisi(d)}</div>
    {plot(g.g1_waffle_kecamatan(d, fs=FS - 1), KOL2, 190)}</div>
  <div class="panel"><div class="ptitle s">Bangunan kosong dan rusak per kecamatan</div><div class="take">{ket_bar(d)}</div>
    {plot(bar_poster(d, FS - 1), KOL2, 190)}</div>
</div>

<div class="row3">
  {kartu(dict(by[7], judul="lingkungan rusak: sekitar bangunan rusak vs baik"), ket_lingkungan(by[7]), plot(garis_poster(d, FS - 1), KOL3, TINGGI_KARTU), "Kondisi lingkungan sekitar bangunan",
        f'<div class="bek bek-kartu">{bekantan("gelantung", 104)}</div>')}
  {kartu(by[4], ket_kosong(d, by[4]), plot(g.g4_donat(d, fs=FS - 1), KOL3, TINGGI_KARTU), "% rusak menurut status hunian",
        f'<div class="bek bek-kartu bek-duduk">{bekantan("melambai", 104)}</div>')}
  {kartu(by[6], ket_ruko(d), plot(waffle_jenis_poster(d, FS - 1), KOL3, TINGGI_KARTU), "Status hunian (1 kotak = 1%)",
        f'<div class="bek bek-kartu">{bekantan("gelantung1", 104)}</div>')}
</div>

<div class="rek"><div class="h">{rumah_banjar(58, None, garis="#F2B7C3", air=True)}<span>Dampak &amp;<br>Rekomendasi</span></div><ol>
  {''.join(f'<li><span>{esc(t)}</span></li>' for t in rek)}
</ol></div>

<div class="foot">
  <div>Sumber: {g.sumber_teks(d)}, n = {k['n']} bangunan. Indikasi awal, bukan bukti sebab-akibat. ⚠ = n &lt; {ins.N_KECIL}.</div>
  <div style="text-align:right;white-space:nowrap">{esc(IDENTITAS)}</div>
</div>
</div></body></html>"""



def main():
    OUT.mkdir(exist_ok=True)
    d = g.muat()
    html_file = OUT / "poster.html"
    html_file.write_text(susun(d), encoding="utf-8")
    print("HTML :", html_file)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright belum terpasang; hanya poster.html yang dibuat.")
        return
    with sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception:   # Chromium Playwright belum dipasang: pakai Edge/Chrome yang sudah ada di komputer
            try:
                b = p.chromium.launch(channel="msedge")
            except Exception:
                b = p.chromium.launch(channel="chrome")
        pg = b.new_page(viewport={"width": 1123, "height": 1587}, device_scale_factor=3)
        pg.goto(html_file.resolve().as_uri())
        pg.wait_for_timeout(1500)
        # cek isi yang meluber: tinggi halaman, dan elemen yang keluar dari kotaknya
        luber = pg.evaluate("""(() => {
            const e = document.querySelector('.page'); const out = [];
            if (e.scrollHeight > e.clientHeight) out.push('halaman ' + (e.scrollHeight - e.clientHeight) + 'px');
            for (const el of document.querySelectorAll('.hdr, .hl, .hr, .panel, .card, .uta, .rek, .cb')) {
                if (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1)
                    out.push(el.className + ' ' + (el.scrollWidth - el.clientWidth) + 'x' + (el.scrollHeight - el.clientHeight));
            }
            const p = e.getBoundingClientRect();
            for (const el of e.children) { if (el.classList.contains('pinggir')) continue;   // hiasan tepi memang di margin
                const r = el.getBoundingClientRect();
                if (r.right > p.right - 37 || r.bottom > p.bottom - 23) out.push('keluar margin: ' + el.className); }
            return out; })()""")
        for x in luber:
            print("PERINGATAN: isi meluber ->", x)
        pg.pdf(path=str(OUT / "poster.pdf"), width="297mm", height="420mm", print_background=True,
               margin=dict(top="0", right="0", bottom="0", left="0"))
        pg.locator(".page").screenshot(path=str(OUT / "poster.png"))
        b.close()
    print("PDF  :", OUT / "poster.pdf")
    print("PNG  :", OUT / "poster.png")


if __name__ == "__main__":
    main()
