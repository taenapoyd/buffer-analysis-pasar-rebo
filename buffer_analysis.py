"""
=============================================================
TASK 8 – Buffer Analysis: Kecamatan Pasar Rebo, Jakarta Timur
Mata Kuliah: Kapita Selekta-GIS
Tools: Python + GeoPandas + Shapely + Matplotlib + Folium
=============================================================

Struktur file yang dibutuhkan (letakkan di folder yang sama):
  - bangunan.geojson
  - fasilitas.geojson
  - pasar_rebo.geojson

Instalasi dependensi (jalankan sekali):
  pip install geopandas shapely matplotlib folium pandas
=============================================================
"""

import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import folium
from shapely.ops import unary_union
import warnings
warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────
# 1. LOAD DATA
# ─────────────────────────────────────────────
print("=" * 55)
print("  BUFFER ANALYSIS – KECAMATAN PASAR REBO")
print("=" * 55)

print("\n[1/5] Memuat data...")

bangunan  = gpd.read_file("bangunan.geojson")
fasilitas = gpd.read_file("fasilitas.geojson")
kecamatan = gpd.read_file("pasar_rebo.geojson")

print(f"  ✓ Bangunan  : {len(bangunan):,} fitur | CRS: {bangunan.crs}")
print(f"  ✓ Fasilitas : {len(fasilitas):,} fitur | CRS: {fasilitas.crs}")
print(f"  ✓ Kecamatan : {len(kecamatan):,} fitur | CRS: {kecamatan.crs}")

# ─────────────────────────────────────────────
# 2. REPROJECT KE UTM (meter) – EPSG:32748
# ─────────────────────────────────────────────
print("\n[2/5] Reproyek ke UTM Zone 48S (EPSG:32748)...")

UTM = "EPSG:32748"
bangunan  = bangunan.to_crs(UTM)
fasilitas = fasilitas.to_crs(UTM)
kecamatan = kecamatan.to_crs(UTM)

# Clip bangunan & fasilitas ke batas kecamatan
bangunan  = gpd.clip(bangunan,  kecamatan)
fasilitas = gpd.clip(fasilitas, kecamatan)

print(f"  ✓ Setelah clip – Bangunan: {len(bangunan):,} | Fasilitas: {len(fasilitas):,}")

# ─────────────────────────────────────────────
# 3. BUAT BUFFER + DISSOLVE
# ─────────────────────────────────────────────
BUFFER_RADIUS = 950   # meter

print(f"\n[3/5] Membuat buffer {BUFFER_RADIUS} m & dissolve...")

fasilitas["geometry_buf"] = fasilitas.geometry.buffer(BUFFER_RADIUS)
buf_gdf = fasilitas.set_geometry("geometry_buf")[["geometry_buf"]].copy()
buf_gdf = buf_gdf.rename_geometry("geometry")

# Dissolve: gabung semua buffer jadi 1 zona
dissolved = buf_gdf.dissolve()
dissolved = gpd.clip(dissolved, kecamatan)   # potong ke batas kecamatan

print(f"  ✓ Buffer dissolved – area: {dissolved.geometry.area.values[0]/1e6:.2f} km²")

# ─────────────────────────────────────────────
# 4. SPATIAL JOIN / INTERSECT
# ─────────────────────────────────────────────
print("\n[4/5] Intersect bangunan dengan zona buffer...")

# Tambah centroid untuk bangunan polygon (spatial join butuh titik atau overlap)
if bangunan.geometry.geom_type.isin(["Polygon","MultiPolygon"]).all():
    bangunan_pt = bangunan.copy()
    bangunan_pt["geometry"] = bangunan.geometry.centroid
else:
    bangunan_pt = bangunan.copy()

join = gpd.sjoin(bangunan_pt, dissolved, how="left", predicate="within")
bangunan["dalam_buffer"] = ~join["index_right"].isna()

n_total   = len(bangunan)
n_dalam   = bangunan["dalam_buffer"].sum()
n_luar    = n_total - n_dalam
pct_dalam = n_dalam / n_total * 100
pct_luar  = 100 - pct_dalam

print(f"\n  {'─'*40}")
print(f"  {'Kategori':<20} {'Jumlah':>8}  {'Persen':>7}")
print(f"  {'─'*40}")
print(f"  {'Dalam buffer':<20} {n_dalam:>8,}  {pct_dalam:>6.1f}%")
print(f"  {'Luar buffer':<20} {n_luar:>8,}  {pct_luar:>6.1f}%")
print(f"  {'Total':<20} {n_total:>8,}  {'100.0%':>7}")
print(f"  {'─'*40}")

# ─────────────────────────────────────────────
# 5A. PETA STATIS (Matplotlib)
# ─────────────────────────────────────────────
print("\n[5/5] Membuat visualisasi...")

fig, axes = plt.subplots(1, 2, figsize=(18, 9))
fig.patch.set_facecolor("#F0F4F8")

# ── Panel kiri: peta utama ──
ax = axes[0]
ax.set_facecolor("#EAF2FB")

kecamatan.boundary.plot(ax=ax, color="#1A237E", linewidth=2, zorder=5)
dissolved.plot(ax=ax, color="#A5D6A7", alpha=0.45, zorder=2, label=f"Zona buffer (±{BUFFER_RADIUS} m)")

bangunan[~bangunan["dalam_buffer"]].plot(
    ax=ax, color="#9E9E9E", markersize=4, alpha=0.6, zorder=3, label="Tidak terjangkau"
)
bangunan[bangunan["dalam_buffer"]].plot(
    ax=ax, color="#1B5E20", markersize=5, alpha=0.85, zorder=4, label="Terjangkau"
)
fasilitas.plot(
    ax=ax, color="#D32F2F", markersize=60, marker="^", zorder=6, label="Fasilitas"
)

from matplotlib.ticker import MaxNLocator

ax.xaxis.set_major_locator(MaxNLocator(5))
plt.setp(ax.get_xticklabels(), rotation=30, ha="right")

# skala bar sederhana
x0, x1 = ax.get_xlim()
y0, y1 = ax.get_ylim()
scale_x = x0 + (x1-x0)*0.05
scale_y = y0 + (y1-y0)*0.04
ax.plot([scale_x, scale_x+1000], [scale_y, scale_y], color="black", linewidth=3)
ax.text(scale_x+500, scale_y+(y1-y0)*0.015, "1 km",
        ha="center", va="bottom", fontsize=8, color="black")

# ── Panel kanan: statistik ──
ax2 = axes[1]
ax2.set_facecolor("#F0F4F8")
ax2.axis("off")

# Pie chart
pie_ax = fig.add_axes([0.55, 0.38, 0.38, 0.45])
pie_ax.set_facecolor("#F0F4F8")
wedges, texts, autotexts = pie_ax.pie(
    [n_dalam, n_luar],
    labels=["Terjangkau", "Tidak Terjangkau"],
    colors=["#1B5E20", "#9E9E9E"],
    autopct="%1.1f%%",
    startangle=90,
    labeldistance=1.15,   # tambahkan ini
    pctdistance=0.6,
    textprops={"fontsize": 8}
)
for at in autotexts:
    at.set_fontsize(12)
    at.set_fontweight("bold")
    at.set_color("white")
pie_ax.set_title("Statistik Analisis Buffer", fontsize=12, fontweight="bold", color="#1A237E", pad=10)

# Tabel ringkasan
tabel_ax = fig.add_axes([0.565, 0.10, 0.38, 0.28])
tabel_ax.axis("off")
tabel_data = [
    ["Dalam buffer", f"{n_dalam:,}", f"{pct_dalam:.1f}%"],
    ["Luar buffer",  f"{n_luar:,}",  f"{pct_luar:.1f}%"],
    ["Total",        f"{n_total:,}", "100.0%"],
]
tbl = tabel_ax.table(
    cellText=tabel_data,
    colLabels=["Kategori", "Jumlah", "Persen"],
    loc="center", cellLoc="center"
)
tbl.auto_set_font_size(False)
tbl.set_fontsize(11)
tbl.scale(1, 2)
for (r, c), cell in tbl.get_celld().items():
    if r == 0:
        cell.set_facecolor("#1A237E")
        cell.set_text_props(color="white", fontweight="bold")
    elif r % 2 == 0:
        cell.set_facecolor("#BBDEFB")
    else:
        cell.set_facecolor("#E3F2FD")
    cell.set_edgecolor("#90A4AE")

fig.suptitle("Jangkauan Buffer Fasilitas Kesehatan terhadap Bangunan di Kecamatan Pasar Rebo, Jakarta Timur",
             fontsize=14, fontweight="bold", color="#263238", y=0.99)
fig.text(0.5, 0.01, "Sumber data: BPS, OpenStreetMap, Data Fasilitas & Bangunan",
         ha="center", fontsize=9, color="#607D8B")

plt.tight_layout(rect=[0, 0.03, 1, 0.98])
plt.savefig("buffer_analysis_pasar_rebo.png", dpi=150, bbox_inches="tight")
print("  ✓ Peta statis disimpan: buffer_analysis_pasar_rebo.png")

# ─────────────────────────────────────────────
# 5B. PETA INTERAKTIF (Folium)
# ─────────────────────────────────────────────

def fix_timestamps(gdf):
    """Konversi semua kolom Timestamp ke string agar bisa di-serialize JSON oleh Folium."""
    gdf = gdf.copy()
    for col in gdf.columns:
        if col == "geometry":
            continue
        if pd.api.types.is_datetime64_any_dtype(gdf[col]):
            gdf[col] = gdf[col].astype(str)
        else:
            # tangani juga objek Timestamp individual di kolom object
            try:
                gdf[col] = gdf[col].apply(
                    lambda x: str(x) if isinstance(x, pd.Timestamp) else x
                )
            except Exception:
                pass
    return gdf

# Konversi kembali ke WGS84 untuk Folium
bangunan_4326  = fix_timestamps(bangunan.to_crs("EPSG:4326"))
fasilitas_4326 = fix_timestamps(fasilitas.to_crs("EPSG:4326"))
dissolved_4326 = dissolved.to_crs("EPSG:4326")
kecamatan_4326 = kecamatan.to_crs("EPSG:4326")

center = kecamatan_4326.geometry.centroid.iloc[0]
m = folium.Map(location=[center.y, center.x], zoom_start=14,
               tiles="CartoDB positron")

# Layer: batas kecamatan
folium.GeoJson(
    kecamatan_4326.__geo_interface__,
    name="Batas Kecamatan",
    style_function=lambda x: {
        "color": "#1A237E", "weight": 2.5,
        "fillOpacity": 0, "dashArray": "5,5"
    }
).add_to(m)

# Layer: zona buffer
folium.GeoJson(
    dissolved_4326.__geo_interface__,
    name=f"Zona Buffer (±{BUFFER_RADIUS} m)",
    style_function=lambda x: {
        "color": "#2E7D32", "weight": 1.5,
        "fillColor": "#A5D6A7", "fillOpacity": 0.35
    }
).add_to(m)

# Layer: bangunan tidak terjangkau
luar_4326 = bangunan_4326[~bangunan_4326["dalam_buffer"]]
folium.GeoJson(
    luar_4326.__geo_interface__,
    name="Bangunan Tidak Terjangkau",
    style_function=lambda x: {
        "color": "#757575", "weight": 0.5,
        "fillColor": "#BDBDBD", "fillOpacity": 0.7
    },
    tooltip=folium.GeoJsonTooltip(
        fields=[c for c in luar_4326.columns if c not in ["geometry","dalam_buffer"]][:3],
        aliases=["Info"] * 3,
        sticky=False
    )
).add_to(m)

# Layer: bangunan terjangkau
dalam_4326 = bangunan_4326[bangunan_4326["dalam_buffer"]]
folium.GeoJson(
    dalam_4326.__geo_interface__,
    name="Bangunan Terjangkau",
    style_function=lambda x: {
        "color": "#1B5E20", "weight": 0.8,
        "fillColor": "#4CAF50", "fillOpacity": 0.8
    },
    tooltip=folium.GeoJsonTooltip(
        fields=[c for c in dalam_4326.columns if c not in ["geometry","dalam_buffer"]][:3],
        aliases=["Info"] * 3,
        sticky=False
    )
).add_to(m)

# Layer: fasilitas (marker)
for _, row in fasilitas_4326.iterrows():
    pt = row.geometry.centroid if row.geometry.geom_type != "Point" else row.geometry
    popup_info = "<br>".join(
        [f"<b>{k}</b>: {v}" for k, v in row.drop("geometry").items() if pd.notna(v)][:5]
    )
    folium.Marker(
        location=[pt.y, pt.x],
        popup=folium.Popup(popup_info or "Fasilitas", max_width=250),
        tooltip="Fasilitas",
        icon=folium.Icon(color="red", icon="plus-sign", prefix="glyphicon")
    ).add_to(m)

# Legend HTML
legend_html = f"""
<div style="
    position: fixed; bottom: 30px; left: 30px; z-index: 1000;
    background: white; padding: 14px 18px; border-radius: 8px;
    border: 1px solid #ccc; font-family: Arial; font-size: 13px;
    box-shadow: 2px 2px 8px rgba(0,0,0,0.2);">
  <b style="color:#1A237E;">Legenda</b><br><br>
  <span style="background:#A5D6A7;border:1px solid #2E7D32;
        display:inline-block;width:16px;height:10px;margin-right:6px;"></span>
  Zona Buffer (±{BUFFER_RADIUS} m)<br>
  <span style="background:#4CAF50;border:1px solid #1B5E20;
        display:inline-block;width:16px;height:10px;margin-right:6px;"></span>
  Terjangkau ({n_dalam:,} / {pct_dalam:.1f}%)<br>
  <span style="background:#BDBDBD;border:1px solid #757575;
        display:inline-block;width:16px;height:10px;margin-right:6px;"></span>
  Tidak Terjangkau ({n_luar:,} / {pct_luar:.1f}%)<br>
  <span style="color:red;font-size:16px;margin-right:6px;">▲</span>
  Fasilitas ({len(fasilitas):,})<br>
  <span style="border:2px dashed #1A237E;display:inline-block;
        width:16px;height:10px;margin-right:6px;"></span>
  Batas Kecamatan
</div>
"""
m.get_root().html.add_child(folium.Element(legend_html))
folium.LayerControl(collapsed=False).add_to(m)

m.save("buffer_analysis_pasar_rebo_interactive.html")
print("  ✓ Peta interaktif disimpan: buffer_analysis_pasar_rebo_interactive.html")

# ─────────────────────────────────────────────
# 6. ANALISIS MULTI-RADIUS (bonus)
# ─────────────────────────────────────────────
print("\n[Bonus] Analisis multi-radius...")
print(f"  {'Radius':>8} | {'Dalam':>8} | {'Persen':>8}")
print(f"  {'-'*35}")

for r in [500, 750, 950, 1200]:
    buf_r  = fasilitas.copy()
    buf_r["geometry"] = buf_r.geometry.buffer(r)
    diss_r = buf_r.dissolve()
    diss_r = gpd.clip(diss_r, kecamatan)
    join_r = gpd.sjoin(bangunan_pt, diss_r, how="left", predicate="within")
    n_r    = (~join_r["index_right"].isna()).sum()
    print(f"  {r:>6} m  | {n_r:>8,} | {n_r/n_total*100:>7.1f}%")

# ─────────────────────────────────────────────
# SELESAI
# ─────────────────────────────────────────────
print("\n" + "=" * 55)
print("  ANALISIS SELESAI")
print("  Output:")
print("    1. buffer_analysis_pasar_rebo.png       (peta statis)")
print("    2. buffer_analysis_pasar_rebo_interactive.html (interaktif)")
print("=" * 55)

plt.show()