import csv
import itertools
import json
import os
import re
import time
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import networkx as nx
import pandas as pd
import requests

BASE = Path("hasil_slr")
DIR_NET = BASE / "network_analysis"
DIR_VIS = BASE / "visualisasi"
DIR_NET.mkdir(parents=True, exist_ok=True)
DIR_VIS.mkdir(parents=True, exist_ok=True)

EMAIL = os.environ.get("OPENALEX_EMAIL", "")
HEADERS = {"User-Agent": f"SLR-Network-Analysis/1.0 (mailto:{EMAIL})" if EMAIL else "SLR-Network-Analysis/1.0"}

# Abstrak tambahan dari verifikasi manual DOI (untuk artikel yang abstraknya kosong di CSV)
EXTRA_ABSTRACTS = {
    "ART04": "Spectrotemporal features Harmonized Landsat Sentinel-2 HLS crop type mapping cloud masking temporal compositing gap filling Random Forest overall accuracy 96.62 Kappa 0.95 Google Earth Engine",
    "ART13": "Google Earth Engine LULC land use land cover Landsat 8 Sentinel-1 Sentinel-2 Convolutional Neural Network CNN Random Forest RF hybrid progressive cloud masking radiometric calibration plantations fallow land overall accuracy 96.39",
    "ART16": "Agricultural Land Use and Land Cover LULC Nile Delta Sentinel-1 Sentinel-2 Machine Learning Deep Learning XGB Random Forest LSTM data fusion overall accuracy 94.4",
}

# Kamus istilah terstandar untuk Keyword Co-occurrence (fokus SLR topik ini)
TERM_PATTERNS = {
    "Sentinel-2": r"sentinel-?2|\bhls\b",
    "Sentinel-1 / SAR": r"sentinel-?1|\bsar\b|synthetic aperture radar",
    "Landsat": r"landsat",
    "Cloud Masking": r"cloud masking|cloud cover",
    "Gap-Filling / Rekonstruksi": r"gap[- ]?filling|reconstruct|interpolat|compositing",
    "Multitemporal / Time Series": r"multitemporal|multi-temporal|time[- ]?series|spectrotemporal",
    "Multi-Sensor Fusion": r"fusion|multisensor|multi-sensor|multi-modal|cross-modal|synergistic",
    "Deep Learning": r"deep learning|neural network",
    "CNN": r"\bcnn\b|convolutional neural|u-net|r-cnn",
    "Transformer": r"transformer",
    "LSTM / RNN": r"\blstm\b|\brnn\b|recurrent neural",
    "Random Forest": r"random forest|\brf\b",
    "Boosting (XGB/LightGBM)": r"\bxgb\b|xgboost|lightgbm",
    "Crop Type Mapping": r"crop (type )?mapping|crop classification|winter wheat|rice mapping|cultivated land",
    "Plantation Mapping": r"plantation|tea plantation|coffee plantation",
    "LULC Classification": r"\blulc\b|land cover|land use",
    "Google Earth Engine": r"google earth engine|\bgee\b",
    "Vegetation Indices (NDVI)": r"\bndvi\b|\bndmi\b|vegetation index|vegetation indices",
}

def fetch_openalex(doi):
    if not doi:
        return None
    url = f"https://api.openalex.org/works/https://doi.org/{doi}"
    params = {"mailto": EMAIL} if EMAIL else {}
    try:
        r = requests.get(url, params=params, headers=HEADERS, timeout=20)
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return None

def save_graph_metrics(G, prefix):
    rows = []
    if G.number_of_nodes() > 0:
        deg_c = nx.degree_centrality(G)
        bet_c = nx.betweenness_centrality(G, weight="weight") if G.number_of_edges() > 0 else {n: 0.0 for n in G.nodes()}
        clo_c = nx.closeness_centrality(G) if G.number_of_edges() > 0 else {n: 0.0 for n in G.nodes()}
        try:
            pr = nx.pagerank(G, weight="weight") if G.number_of_edges() > 0 else {n: 1.0 / G.number_of_nodes() for n in G.nodes()}
        except Exception:
            pr = {n: 0.0 for n in G.nodes()}
        for n, data in G.nodes(data=True):
            rows.append({
                "node": n,
                "freq": data.get("freq", 1),
                "degree": G.degree(n),
                "weighted_degree": sum(d.get("weight", 1) for _, _, d in G.edges(n, data=True)),
                "degree_centrality": round(deg_c[n], 4),
                "betweenness_centrality": round(bet_c[n], 4),
                "closeness_centrality": round(clo_c[n], 4),
                "pagerank": round(pr[n], 4),
            })
        rows.sort(key=lambda x: (-x["degree"], -x["pagerank"], x["node"]))
    pd.DataFrame(rows).to_csv(DIR_NET / f"{prefix}_nodes.csv", index=False, encoding="utf-8-sig")

    edges = [{"source": u, "target": v, "weight": d.get("weight", 1)} for u, v, d in G.edges(data=True)]
    edges.sort(key=lambda x: (-x["weight"], x["source"], x["target"]))
    pd.DataFrame(edges).to_csv(DIR_NET / f"{prefix}_edges.csv", index=False, encoding="utf-8-sig")
    return rows, edges

def plot_network(G, title, filename, node_color="#2b6cb0", layout_k=0.9):
    if G.number_of_nodes() == 0:
        return
    plt.figure(figsize=(11, 8), dpi=200)
    pos = nx.spring_layout(G, seed=42, k=layout_k)
    freqs = [G.nodes[n].get("freq", 1) for n in G.nodes()]
    sizes = [250 + f * 180 for f in freqs]
    widths = [0.8 + d.get("weight", 1) * 0.8 for _, _, d in G.edges(data=True)]

    nx.draw_networkx_edges(G, pos, alpha=0.35, width=widths, edge_color="#718096")
    nx.draw_networkx_nodes(G, pos, node_size=sizes, node_color=node_color, alpha=0.88, edgecolors="#1a202c", linewidths=0.8)
    nx.draw_networkx_labels(G, pos, font_size=8.5, font_weight="bold", font_color="#1a202c")
    plt.title(title, fontsize=13, fontweight="bold", pad=12)
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(DIR_VIS / filename, dpi=200)
    plt.close()

# 1. Baca data screening & perkaya lewat OpenAlex
df_all = pd.read_csv(BASE / "screening_hasil.csv", encoding="utf-8-sig")
df_inc = df_all[df_all["status_screening"] == "Included"].copy()

enriched = []
G_auth = nx.Graph()
G_kw = nx.Graph()
G_bib = nx.Graph()
art_refs = {}

print("=== 1. PENGAYAAN METADATA OPENALEX (11 ARTIKEL FINAL) ===")
for _, r in df_inc.iterrows():
    aid = r["article_id"]
    doi = str(r.get("doi") or "").strip()
    oa = fetch_openalex(doi)
    time.sleep(0.25)

    authors_full = []
    countries = set()
    oa_keywords = []
    cited_by = 0
    refs = set()

    if oa:
        for au in oa.get("authorships", []):
            name = (au.get("author") or {}).get("display_name")
            if name:
                authors_full.append(name)
            for inst in au.get("institutions", []):
                if inst.get("country_code"):
                    countries.add(inst["country_code"])
        oa_keywords = [k.get("display_name") for k in oa.get("keywords", []) if k.get("display_name")]
        cited_by = oa.get("cited_by_count") or 0
        refs = set(oa.get("referenced_works") or [])

    if not authors_full and pd.notna(r.get("authors")):
        authors_full = [str(r["authors"]).strip()]

    # Ekstrak kata kunci domain terstandar dari judul + abstrak
    text_blob = f"{r.get('title', '')} {r.get('abstract', '')} {EXTRA_ABSTRACTS.get(aid, '')}".lower()
    domain_terms = [term for term, pat in TERM_PATTERNS.items() if re.search(pat, text_blob)]

    # Tambah ke Co-authorship Graph
    for a in authors_full:
        G_auth.add_node(a, freq=G_auth.nodes[a]["freq"] + 1 if a in G_auth else 1)
    for u, v in itertools.combinations(sorted(set(authors_full)), 2):
        G_auth.add_edge(u, v, weight=G_auth[u][v]["weight"] + 1 if G_auth.has_edge(u, v) else 1)

    # Tambah ke Keyword Co-occurrence Graph
    for t in domain_terms:
        G_kw.add_node(t, freq=G_kw.nodes[t]["freq"] + 1 if t in G_kw else 1)
    for u, v in itertools.combinations(sorted(set(domain_terms)), 2):
        G_kw.add_edge(u, v, weight=G_kw[u][v]["weight"] + 1 if G_kw.has_edge(u, v) else 1)

    art_refs[aid] = refs
    G_bib.add_node(f"{aid} ({int(r['year'])})", freq=max(1, cited_by // 5 + 1))

    enriched.append({
        "article_id": aid,
        "year": int(r["year"]),
        "title": r["title"],
        "authors_full": "; ".join(authors_full),
        "n_authors": len(authors_full),
        "countries": "; ".join(sorted(countries)),
        "cited_by_count": cited_by,
        "n_references": len(refs),
        "oa_keywords": "; ".join(oa_keywords),
        "domain_terms": "; ".join(domain_terms),
        "journal": r.get("journal", ""),
        "doi": doi,
    })
    print(f"[{aid}] Penulis: {len(authors_full):2d} | Negara: {','.join(sorted(countries)) or '-':6s} | Sitasi: {cited_by:3d} | Ref: {len(refs):2d} | Terms: {len(domain_terms)}")

pd.DataFrame(enriched).to_csv(DIR_NET / "artikel_final_enriched.csv", index=False, encoding="utf-8-sig")

# Bangun Bibliographic Coupling Graph (berdasarkan referensi bersama)
id_to_label = {e["article_id"]: f"{e['article_id']} ({e['year']})" for e in enriched}
for a1, a2 in itertools.combinations(sorted(art_refs.keys()), 2):
    shared = len(art_refs[a1].intersection(art_refs[a2]))
    if shared > 0:
        G_bib.add_edge(id_to_label[a1], id_to_label[a2], weight=shared)

# 2. Simpan metrik jaringan & buat visualisasi
auth_nodes, auth_edges = save_graph_metrics(G_auth, "coauthorship")
kw_nodes, kw_edges = save_graph_metrics(G_kw, "keyword")
bib_nodes, bib_edges = save_graph_metrics(G_bib, "bibcoupling")

plot_network(G_auth, "Co-authorship Network (11 Artikel Final SLR)", "network_coauthorship.png", node_color="#4c51bf", layout_k=0.6)
plot_network(G_kw, "Keyword Co-occurrence Network: Cloud Cover & Agricultural LULC", "network_keywords.png", node_color="#2f855a", layout_k=1.1)
plot_network(G_bib, "Bibliographic Coupling Network (Shared References)", "network_bibcoupling.png", node_color="#dd6b20", layout_k=1.0)

# 3. Buat Grafik Tren Publikasi (Scopus 34 vs Included 11)
years = list(range(2016, 2027))
c_all = Counter(df_all["year"].astype(int))
c_inc = Counter(df_inc["year"].astype(int))
plt.figure(figsize=(9, 4.8), dpi=200)
x = range(len(years))
plt.bar([i - 0.18 for i in x], [c_all[y] for y in years], width=0.36, label="Hasil Pencarian Scopus (n=34)", color="#a0aec0")
plt.bar([i + 0.18 for i in x], [c_inc[y] for y in years], width=0.36, label="Lolos Screening / Included (n=11)", color="#2b6cb0")
plt.xticks(x, years)
plt.ylabel("Jumlah Artikel")
plt.xlabel("Tahun Publikasi")
plt.title("Tren Publikasi Penelitian (2016–2026)", fontsize=12, fontweight="bold")
plt.legend()
plt.grid(axis="y", linestyle="--", alpha=0.4)
plt.tight_layout()
plt.savefig(DIR_VIS / "tren_publikasi.png", dpi=200)
plt.close()

# 4. Buat Diagram Alur PRISMA 2020
fig, ax = plt.subplots(figsize=(9.5, 7.5), dpi=200)
ax.set_xlim(0, 10)
ax.set_ylim(0, 10)
ax.axis("off")

def draw_box(x, y, w, h, text, fc="#ebf8ff", ec="#2b6cb0", bold_title=True):
    rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.12", facecolor=fc, edgecolor=ec, linewidth=1.4)
    ax.add_patch(rect)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=9, color="#1a202c")

ax.text(5, 9.6, "Diagram Alur PRISMA 2020 — SLR Cloud Cover & Agricultural LULC", ha="center", va="center", fontsize=12, fontweight="bold")
draw_box(0.6, 7.8, 4.4, 1.3, "Identification\nRekaman diidentifikasi dari basis data:\n• Scopus (n = 34)\n• ScienceDirect (n = 0; HTTP 401)\n• Web of Science (n = 0; Pending)", fc="#ebf8ff", ec="#2b6cb0")
draw_box(5.8, 7.9, 3.6, 1.1, "Rekaman dihapus sebelum screening:\n• Duplikat dihapus (n = 0)", fc="#fff5f5", ec="#c53030")
draw_box(0.6, 5.5, 4.4, 1.3, "Screening\nRekaman disaring berdasarkan\nJudul & Abstrak (n = 34)", fc="#e6fffa", ec="#2c7a7b")
draw_box(5.8, 5.2, 3.6, 1.8, "Rekaman dieksklusi (n = 23):\n• EC1 Non-pertanian (n = 14)\n• EC2 Non-satelit LULC / UAV / IoT (n = 7)\n• EC3 Artikel review/survei (n = 2)", fc="#fff5f5", ec="#c53030")
draw_box(0.6, 3.1, 4.4, 1.3, "Eligibility & Ketersediaan PDF\nArtikel relevan untuk sintesis (n = 11)\n• PDF OA otomatis (n = 1)\n• PDF perlu unduh manual/institusi (n = 10)", fc="#fefcbf", ec="#b7791f")
draw_box(0.6, 0.9, 4.4, 1.2, "Included\nStudi akhir dalam SLR & Network Analysis\n(n = 11 artikel, 2020–2026)", fc="#f0fff4", ec="#2f855a")

arrow = dict(arrowstyle="->", color="#2d3748", lw=1.5)
ax.annotate("", xy=(5.7, 8.45), xytext=(5.1, 8.45), arrowprops=arrow)
ax.annotate("", xy=(2.8, 6.95), xytext=(2.8, 7.7), arrowprops=arrow)
ax.annotate("", xy=(5.7, 6.15), xytext=(5.1, 6.15), arrowprops=arrow)
ax.annotate("", xy=(2.8, 4.55), xytext=(2.8, 5.4), arrowprops=arrow)
ax.annotate("", xy=(2.8, 2.25), xytext=(2.8, 3.0), arrowprops=arrow)

plt.tight_layout()
plt.savefig(DIR_VIS / "prisma_2020.png", dpi=200)
plt.close()

print("\n=== 2. RINGKASAN STATISTIK JARINGAN ===")
for name, G in [("Co-authorship", G_auth), ("Keyword Co-occurrence", G_kw), ("Bibliographic Coupling", G_bib)]:
    comps = nx.number_connected_components(G) if G.number_of_nodes() > 0 else 0
    dens = nx.density(G) if G.number_of_nodes() > 1 else 0.0
    print(f"- {name:22s}: Nodes={G.number_of_nodes():2d} | Edges={G.number_of_edges():3d} | Density={dens:.3f} | Components={comps}")

print("\n=== 3. TOP 8 KATA KUNCI (BERDASARKAN DEGREE & PAGERANK) ===")
for row in kw_nodes[:8]:
    print(f"- {row['node']:28s} | Freq={row['freq']:2d} | Deg={row['degree']:2d} | Betw={row['betweenness_centrality']:.4f} | PR={row['pagerank']:.4f}")

print("\n=== 4. PASANGAN ARTIKEL DENGAN REFERENSI BERSAMA (BIBLIOGRAPHIC COUPLING) ===")
if bib_edges:
    for e in bib_edges:
        print(f"- {e['source']} <--> {e['target']} : {e['weight']} referensi bersama")
else:
    print("- Tidak ada referensi bersama yang terdeteksi di OpenAlex (normal untuk korpus kecil 11 artikel lintas sub-topik).")

print("\n=== 5. FILE VISUALISASI TERSIMPAN DI hasil_slr/visualisasi/ ===")
for p in sorted(DIR_VIS.glob("*.png")):
    print(f"- {p}")
