from collections import defaultdict
from itertools import combinations
from pathlib import Path
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd

EDGES_CSV = Path("hasil_slr/referensi_edges.csv")
OUT_DIR = Path("hasil_slr")

# Minimal berapa kali sebuah referensi dikutip agar masuk ke Graf Sitasi
MIN_KUTIPAN_REF = 3
# Minimal berapa referensi yang sama agar 2 jurnal dihubungkan di Graf Bibliographic Coupling
MIN_REF_SAMA = 2


def buat_graf_sitasi(df):
    """Graf berarah: Jurnal Sumber -> Referensi Inti (yang dikutip >= MIN_KUTIPAN_REF)."""
    ref_counts = df["ref_oa_id"].value_counts()
    ref_inti = set(ref_counts[ref_counts >= MIN_KUTIPAN_REF].index)

    # Jika terlalu sedikit, otomatis turunkan ambang batas jadi 2
    ambang = MIN_KUTIPAN_REF
    if len(ref_inti) < 5:
        ambang = 2
        ref_inti = set(ref_counts[ref_counts >= ambang].index)

    sub = df[df["ref_oa_id"].isin(ref_inti)].copy()
    G = nx.DiGraph()

    # Label singkat untuk node referensi: R01, R02, ...
    ref_sorted = ref_counts.loc[list(ref_inti)].sort_values(ascending=False)
    ref_label_map = {}
    ref_info_rows = []

    for i, (rid, cnt) in enumerate(ref_sorted.items(), start=1):
        kode = f"R{i:02d}"
        ref_label_map[rid] = kode
        row_sample = sub[sub["ref_oa_id"] == rid].iloc[0]
        ref_info_rows.append({
            "kode_graf": kode,
            "ref_oa_id": rid,
            "jumlah_pengutip": int(cnt),
            "tahun": row_sample.get("ref_year", ""),
            "judul": row_sample.get("ref_title", ""),
            "doi": row_sample.get("ref_doi", ""),
        })
        G.add_node(kode, tipe="referensi", count=int(cnt))

    for _, row in sub.iterrows():
        src = row["source_code"]
        dst = ref_label_map[row["ref_oa_id"]]
        if not G.has_node(src):
            G.add_node(src, tipe="jurnal", count=1)
        G.add_edge(src, dst)

    # Simpan daftar keterangan kode R01, R02, ... ke CSV agar mudah dibaca
    pd.DataFrame(ref_info_rows).to_csv(
        OUT_DIR / "legenda_referensi_inti.csv", index=False, encoding="utf-8-sig"
    )

    # Gambar graf
    plt.figure(figsize=(14, 10))
    pos = nx.spring_layout(G, k=0.75, iterations=60, seed=42)

    jurnal_nodes = [n for n, d in G.nodes(data=True) if d["tipe"] == "jurnal"]
    ref_nodes = [n for n, d in G.nodes(data=True) if d["tipe"] == "referensi"]
    ref_sizes = [250 + G.nodes[n]["count"] * 130 for n in ref_nodes]

    nx.draw_networkx_edges(
        G, pos, alpha=0.35, edge_color="#888888", arrows=True, arrowsize=10
    )
    nx.draw_networkx_nodes(
        G, pos, nodelist=jurnal_nodes, node_color="#4A90E2", node_size=320,
        label="Jurnal Hasil Crawling (ART)"
    )
    nx.draw_networkx_nodes(
        G, pos, nodelist=ref_nodes, node_color="#F5A623", node_size=ref_sizes,
        edgecolors="#B36B00", linewidths=1.2,
        label=f"Referensi Inti (dikutip >= {ambang} jurnal)"
    )
    nx.draw_networkx_labels(G, pos, font_size=8, font_weight="bold")

    plt.title(
        f"Graf Sitasi Jurnal ke Referensi Inti (Ambang >= {ambang} Pengutip)",
        fontsize=14, fontweight="bold"
    )
    plt.legend(scatterpoints=1, loc="upper right", frameon=True)
    plt.axis("off")
    plt.tight_layout()
    out_img = OUT_DIR / "graf_sitasi_referensi.png"
    plt.savefig(out_img, dpi=300)
    plt.close()

    print(f"[1] Graf Sitasi tersimpan : {out_img}")
    print(f"    Node jurnal: {len(jurnal_nodes)} | Node referensi inti: {len(ref_nodes)} | Edge: {G.number_of_edges()}")
    print(f"    Legenda R01..R{len(ref_nodes):02d} tersimpan di: {OUT_DIR / 'legenda_referensi_inti.csv'}")


def buat_graf_bibliographic_coupling(df):
    """Graf tak berarah: menghubungkan 2 jurnal yang mengutip referensi yang sama."""
    ref_to_articles = defaultdict(set)
    for _, row in df.iterrows():
        ref_to_articles[row["ref_oa_id"]].add(row["source_code"])

    pair_weights = defaultdict(int)
    for articles in ref_to_articles.values():
        if len(articles) >= 2:
            for a, b in combinations(sorted(articles), 2):
                pair_weights[(a, b)] += 1

    G = nx.Graph()
    for (a, b), w in pair_weights.items():
        if w >= MIN_REF_SAMA:
            G.add_edge(a, b, weight=w)

    if G.number_of_edges() == 0:
        # Turunkan ke minimal 1 referensi sama jika kosong
        for (a, b), w in pair_weights.items():
            G.add_edge(a, b, weight=w)

    # Simpan statistik degree tiap jurnal ke CSV
    stats = sorted(
        [{"kode_jurnal": n, "jumlah_jurnal_terhubung": d} for n, d in G.degree()],
        key=lambda x: x["jumlah_jurnal_terhubung"],
        reverse=True,
    )
    pd.DataFrame(stats).to_csv(
        OUT_DIR / "statistik_graf_coupling.csv", index=False, encoding="utf-8-sig"
    )

    plt.figure(figsize=(13, 9))
    pos = nx.spring_layout(G, k=0.8, iterations=60, seed=42)

    degrees = dict(G.degree())
    node_sizes = [250 + degrees[n] * 60 for n in G.nodes()]
    edge_widths = [0.6 + G[u][v]["weight"] * 0.4 for u, v in G.edges()]

    nx.draw_networkx_edges(G, pos, width=edge_widths, alpha=0.4, edge_color="#7F8C8D")
    nx.draw_networkx_nodes(
        G, pos, node_color="#2ECC71", node_size=node_sizes,
        edgecolors="#1E8449", linewidths=1.2
    )
    nx.draw_networkx_labels(G, pos, font_size=8.5, font_weight="bold")

    plt.title(
        "Graf Bibliographic Coupling (Jurnal dengan Referensi Bersama)",
        fontsize=14, fontweight="bold"
    )
    plt.axis("off")
    plt.tight_layout()
    out_img = OUT_DIR / "graf_bibliographic_coupling.png"
    plt.savefig(out_img, dpi=300)
    plt.close()

    print(f"[2] Graf Coupling tersimpan: {out_img}")
    print(f"    Node jurnal terhubung: {G.number_of_nodes()} | Edge: {G.number_of_edges()}")
    print(f"    Statistik koneksi tersimpan di: {OUT_DIR / 'statistik_graf_coupling.csv'}")


def main():
    if not EDGES_CSV.exists():
        raise FileNotFoundError(
            f"{EDGES_CSV} belum ada. Jalankan dulu: python ekstrak_referensi.py"
        )
    df = pd.read_csv(EDGES_CSV)
    print(f"Membaca {len(df)} relasi referensi dari {EDGES_CSV}...\n")
    buat_graf_sitasi(df)
    print()
    buat_graf_bibliographic_coupling(df)
    print("\nSELESAI! Buka file .png di folder hasil_slr/ untuk melihat graf.")


if __name__ == "__main__":
    main()
