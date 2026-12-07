from collections import Counter
from itertools import combinations
from pathlib import Path

import matplotlib.cm as cm
import matplotlib.colors as mcolors
import networkx as nx
import pandas as pd
import streamlit as st
from pyvis.network import Network
from streamlit.components.v1 import html

# =====================================================
# 1. KONFIGURASI HALAMAN & PATH DATA
# =====================================================
st.set_page_config(
    page_title="Analisis Sitasi & Ko-Sitasi Jurnal",
    page_icon="📚",
    layout="wide",
)

DATA_DIR = Path(__file__).resolve().parent / "data"
FILE_PAPERS = DATA_DIR / "hasil_gabungan.csv"
FILE_REFS = DATA_DIR / "referensi_paper.csv"
FILE_META = DATA_DIR / "metadata_referensi.csv"


@st.cache_data
def load_data():
    df_papers = pd.read_csv(FILE_PAPERS)
    df_refs = pd.read_csv(FILE_REFS)
    df_meta = pd.read_csv(FILE_META)
    return df_papers, df_refs, df_meta


# =====================================================
# 2. FUNGSI PEMBANGUNAN GRAF & ANALISIS
# =====================================================
def build_paper_graph(df_refs: pd.DataFrame, min_shared: int):
    paper_to_refs = df_refs.groupby("paper_id")["ref_id"].apply(set).to_dict()
    paper_info = (
        df_refs.drop_duplicates("paper_id")
        .set_index("paper_id")[["paper_title", "paper_year", "paper_doi"]]
        .to_dict("index")
    )

    G = nx.Graph()
    for pid, info in paper_info.items():
        G.add_node(pid, title=str(info["paper_title"]))

    edges_rows = []
    for p1, p2 in combinations(paper_to_refs.keys(), 2):
        shared = paper_to_refs[p1] & paper_to_refs[p2]
        if len(shared) >= min_shared:
            G.add_edge(p1, p2, weight=len(shared))
            edges_rows.append({
                "Paper 1": str(paper_info[p1]["paper_title"])[:70],
                "Paper 2": str(paper_info[p2]["paper_title"])[:70],
                "Jumlah Referensi Bersama": len(shared),
            })

    G.remove_nodes_from(list(nx.isolates(G)))

    df_edges = pd.DataFrame(edges_rows)
    if not df_edges.empty:
        df_edges = df_edges.sort_values(
            by="Jumlah Referensi Bersama", ascending=False
        ).reset_index(drop=True)
    return G, df_edges, paper_info


def build_cocitation_graph(
    df_refs: pd.DataFrame,
    df_meta: pd.DataFrame,
    min_cit: int,
    min_weight: int,
):
    ref_counts = df_refs["ref_id"].value_counts().to_dict()
    eligible_refs = {r for r, c in ref_counts.items() if c >= min_cit}

    pair_counts = Counter()
    for _, group in df_refs.groupby("paper_id"):
        refs_in_paper = sorted(set(group["ref_id"]) & eligible_refs)
        for r1, r2 in combinations(refs_in_paper, 2):
            pair_counts[(r1, r2)] += 1

    G_co = nx.Graph()
    for (r1, r2), w in pair_counts.items():
        if w >= min_weight:
            G_co.add_edge(r1, r2, weight=w)

    meta_map = df_meta.set_index("ref_id").to_dict("index")

    ref_rows = []
    for node in G_co.nodes():
        info = meta_map.get(node, {})
        title = info.get("ref_title", node)
        journal = info.get("ref_journal", "Tidak diketahui")
        year = info.get("ref_year", "")
        if pd.isna(title):
            title = node
        if pd.isna(journal):
            journal = "Tidak diketahui"
        if pd.isna(year):
            year = ""
        else:
            year = str(int(year)) if isinstance(year, float) else str(year)

        w_deg = sum(d["weight"] for _, _, d in G_co.edges(node, data=True))
        ref_rows.append({
            "ID Referensi": node,
            "Judul Artikel Referensi": str(title),
            "Jurnal / Sumber": str(journal),
            "Tahun": year,
            "Frekuensi Sitasi": ref_counts.get(node, 0),
            "Degree Ko-Sitasi": G_co.degree(node),
            "Total Skor Ko-Sitasi": w_deg,
        })

    df_cocit_ref = pd.DataFrame(ref_rows)
    if not df_cocit_ref.empty:
        df_cocit_ref = df_cocit_ref.sort_values(
            by=["Total Skor Ko-Sitasi", "Frekuensi Sitasi"],
            ascending=False,
        ).reset_index(drop=True)
        df_cocit_ref.insert(0, "Peringkat", range(1, len(df_cocit_ref) + 1))

        df_cocit_journal = (
            df_cocit_ref[df_cocit_ref["Jurnal / Sumber"] != "Tidak diketahui"]
            .groupby("Jurnal / Sumber", as_index=False)
            .agg(
                Jumlah_Artikel_Referensi=("ID Referensi", "count"),
                Total_Sitasi=("Frekuensi Sitasi", "sum"),
                Total_Skor_Kositasi=("Total Skor Ko-Sitasi", "sum"),
            )
            .sort_values(by="Total_Skor_Kositasi", ascending=False)
            .reset_index(drop=True)
        )
        df_cocit_journal.insert(0, "Peringkat", range(1, len(df_cocit_journal) + 1))
    else:
        df_cocit_journal = pd.DataFrame()

    return G_co, df_cocit_ref, df_cocit_journal, meta_map


def render_clickable_graph(G: nx.Graph, node_attrs: dict, edge_label_prefix: str):
    """Graf interaktif bergaya Viridis: klik bulatan untuk fokus melihat semua garis koneksinya."""
    net = Network(
        height="640px",
        width="100%",
        bgcolor="#ffffff",
        font_color="#111111",
    )

    w_degrees = {
        n: sum(d["weight"] for _, _, d in G.edges(n, data=True)) for n in G.nodes()
    }
    vals = list(w_degrees.values())
    min_v = min(vals) if vals else 0
    max_v = max(vals) if vals else 1
    norm = mcolors.Normalize(vmin=min_v, vmax=max_v if max_v > min_v else min_v + 1)

    for node in G.nodes():
        attr = node_attrs[node]
        score = w_degrees[node]
        size = 14 + (score / (max_v or 1)) * 28
        hex_color = mcolors.to_hex(cm.viridis(norm(score)))

        net.add_node(
            node,
            label=attr["label"],
            title=attr["tooltip"],
            size=size,
            color={
                "background": hex_color,
                "border": "#222222",
                "highlight": {"background": hex_color, "border": "#dc2626"},
            },
        )

    for u, v, data in G.edges(data=True):
        w = data.get("weight", 1)
        net.add_edge(
            u,
            v,
            value=w,
            title=f"{edge_label_prefix}: {w}",
            color={"color": "#cbd5e1", "highlight": "#ef4444", "hover": "#ef4444"},
        )

    net.set_options(
        """
        {
          "physics": {
            "forceAtlas2Based": {
              "gravitationalConstant": -55,
              "centralGravity": 0.015,
              "springLength": 140,
              "springConstant": 0.06
            },
            "solver": "forceAtlas2Based",
            "stabilization": { "iterations": 150 }
          },
          "interaction": {
            "hover": true,
            "selectConnectedEdges": true,
            "tooltipDelay": 100
          },
          "nodes": {
            "font": { "size": 11, "face": "arial" }
          },
          "edges": {
            "smooth": { "type": "continuous" }
          }
        }
        """
    )

    # Script fokus klik: redupkan node & garis lain agar koneksi node yang diklik terlihat jelas
    highlight_js = """
    var allNodes = nodes.get({ returnType: "Object" });
    var allEdges = edges.get({ returnType: "Object" });
    var origNodeColors = {};
    var origEdgeColors = {};
    for (var id in allNodes) { origNodeColors[id] = allNodes[id].color; }
    for (var eid in allEdges) { origEdgeColors[eid] = allEdges[eid].color; }

    network.on("click", function (params) {
        if (params.nodes.length > 0) {
            var selected = params.nodes[0];
            var connectedNodes = new Set(network.getConnectedNodes(selected));
            connectedNodes.add(selected);
            var connectedEdges = new Set(network.getConnectedEdges(selected));

            var nodeUpdates = [];
            for (var id in allNodes) {
                if (connectedNodes.has(id)) {
                    nodeUpdates.push({ id: id, color: origNodeColors[id], font: { color: "#111111" } });
                } else {
                    nodeUpdates.push({ id: id, color: { background: "#e5e7eb", border: "#d1d5db" }, font: { color: "#cbd5e1" } });
                }
            }
            nodes.update(nodeUpdates);

            var edgeUpdates = [];
            for (var eid in allEdges) {
                if (connectedEdges.has(eid)) {
                    edgeUpdates.push({ id: eid, color: { color: "#ef4444" } });
                } else {
                    edgeUpdates.push({ id: eid, color: { color: "rgba(203,213,225,0.12)" } });
                }
            }
            edges.update(edgeUpdates);
        } else {
            var nodeUpdates = [];
            for (var id in allNodes) {
                nodeUpdates.push({ id: id, color: origNodeColors[id], font: { color: "#111111" } });
            }
            nodes.update(nodeUpdates);

            var edgeUpdates = [];
            for (var eid in allEdges) {
                edgeUpdates.push({ id: eid, color: origEdgeColors[eid] });
            }
            edges.update(edgeUpdates);
        }
    });
    return network;
    """

    graph_html = net.generate_html().replace("return network;", highlight_js, 1)
    html(graph_html, height=660, scrolling=False)


# =====================================================
# 3. ANTARMUKA STREAMLIT
# =====================================================
st.title("📚 Analisis Sitasi & Ko-Sitasi Jurnal Ilmiah")
st.markdown(
    "**Topik:** Klasifikasi Multikelas Status Gizi Balita Menggunakan "
    "Cost-Sensitive XGBoost dengan Bayesian Hyperparameter Tuning *(Sumber: Scopus & OpenAlex)*"
)

if not (FILE_PAPERS.exists() and FILE_REFS.exists() and FILE_META.exists()):
    st.error("File dataset di folder `kositasi_jurnal/data/` belum lengkap.")
    st.stop()

df_papers, df_refs, df_meta = load_data()

# Sidebar Filter Ambang Batas
st.sidebar.header("Pengaturan Ambang Graf")
min_cit = st.sidebar.slider("Min. Sitasi Referensi (k)", 2, 10, 3)
min_cocit = st.sidebar.slider("Min. Bobot Ko-Sitasi (w)", 1, 10, 2)
min_shared = st.sidebar.slider("Min. Referensi Bersama Antar-Paper (s)", 1, 10, 2)

G_paper, df_paper_edges, paper_info = build_paper_graph(df_refs, min_shared)
G_co, df_cocit_ref, df_cocit_journal, meta_map = build_cocitation_graph(
    df_refs, df_meta, min_cit, min_cocit
)

# Ringkasan Metrik
m1, m2, m3, m4 = st.columns(4)
m1.metric("Total Paper (Scopus)", len(df_papers))
m2.metric("Relasi Sitasi Diekstrak", len(df_refs))
m3.metric("Edge Paper–Paper", G_paper.number_of_edges())
m4.metric("Node Graf Ko-Sitasi", G_co.number_of_nodes())

tab1, tab2, tab3, tab4 = st.tabs([
    "🏆 Analisis Ko-Sitasi Tertinggi",
    "🕸️ Graf Ko-Sitasi",
    "🔗 Graf Hubungan Paper–Paper",
    "📄 Dataset Paper & Referensi",
])

# --- TAB 1: ANALISIS KO-SITASI TERTINGGI ---
with tab1:
    st.subheader("Jurnal & Artikel dengan Ko-Sitasi Tertinggi")
    if not df_cocit_ref.empty:
        top_ref = df_cocit_ref.iloc[0]
        st.success(
            f"**Artikel Referensi Ko-Sitasi Tertinggi:** {top_ref['Judul Artikel Referensi']} "
            f"({top_ref['Jurnal / Sumber']}, {top_ref['Tahun']}) — "
            f"Total Skor Ko-Sitasi: **{top_ref['Total Skor Ko-Sitasi']}**"
        )

        if not df_cocit_journal.empty:
            top_j = df_cocit_journal.iloc[0]
            st.info(
                f"**Jurnal dengan Total Ko-Sitasi Tertinggi:** {top_j['Jurnal / Sumber']} "
                f"(Total Skor Ko-Sitasi: **{top_j['Total_Skor_Kositasi']}** dari "
                f"{top_j['Jumlah_Artikel_Referensi']} artikel referensi)"
            )

        st.markdown("#### 1. Peringkat Berdasarkan Jurnal / Sumber")
        st.dataframe(df_cocit_journal, use_container_width=True, hide_index=True)

        st.markdown("#### 2. Peringkat Berdasarkan Artikel Referensi")
        st.dataframe(df_cocit_ref, use_container_width=True, hide_index=True)

        c1, c2 = st.columns(2)
        with c1:
            st.download_button(
                "Unduh Peringkat Jurnal Ko-Sitasi (CSV)",
                df_cocit_journal.to_csv(index=False).encode("utf-8-sig"),
                file_name="peringkat_jurnal_kositasi.csv",
                mime="text/csv",
            )
        with c2:
            st.download_button(
                "Unduh Peringkat Artikel Ko-Sitasi (CSV)",
                df_cocit_ref.to_csv(index=False).encode("utf-8-sig"),
                file_name="peringkat_artikel_kositasi.csv",
                mime="text/csv",
            )
    else:
        st.warning("Tidak ada pasangan ko-sitasi pada ambang saat ini. Turunkan nilai k atau w di sidebar.")

# --- TAB 2: GRAF KO-SITASI ---
with tab2:
    st.subheader("Visualisasi Jaringan Ko-Sitasi")
    st.caption("Klik salah satu bulatan untuk menyorot garis koneksinya. Klik area kosong untuk mereset.")
    if G_co.number_of_nodes() > 0:
        co_attrs = {}
        for n in G_co.nodes():
            info = meta_map.get(n, {})
            t = str(info.get("ref_title", n))
            j = str(info.get("ref_journal", "Tidak diketahui"))
            y = info.get("ref_year", "")
            y_str = str(int(y)) if isinstance(y, float) and not pd.isna(y) else str(y)
            w_deg = sum(d["weight"] for _, _, d in G_co.edges(n, data=True))

            co_attrs[n] = {
                "label": (t[:22] + "...") if len(t) > 22 else t,
                "tooltip": (
                    f"Judul: {t}\n"
                    f"Jurnal: {j}\n"
                    f"Tahun: {y_str}\n"
                    f"Terhubung ke: {G_co.degree(n)} referensi\n"
                    f"Total Skor Ko-Sitasi: {w_deg}"
                ),
            }
        render_clickable_graph(G_co, co_attrs, "Dikutip bersama")
    else:
        st.info("Graf ko-sitasi kosong pada pengaturan ambang saat ini.")

# --- TAB 3: GRAF HUBUNGAN PAPER-PAPER ---
with tab3:
    st.subheader("Graf Hubungan Paper dengan Paper (Kopling Bibliografis)")
    st.caption("Klik salah satu bulatan paper untuk melihat paper lain yang terhubung dengannya. Klik area kosong untuk mereset.")
    if G_paper.number_of_edges() > 0:
        p_attrs = {}
        for n in G_paper.nodes():
            info = paper_info.get(n, {})
            t = str(info.get("paper_title", n))
            y = info.get("paper_year", "")
            y_str = str(int(y)) if isinstance(y, float) and not pd.isna(y) else str(y)
            w_deg = sum(d["weight"] for _, _, d in G_paper.edges(n, data=True))

            p_attrs[n] = {
                "label": (t[:22] + "...") if len(t) > 22 else t,
                "tooltip": (
                    f"Judul Paper: {t}\n"
                    f"Tahun: {y_str}\n"
                    f"Terhubung ke: {G_paper.degree(n)} paper lain\n"
                    f"Total Referensi Bersama: {w_deg}"
                ),
            }
        render_clickable_graph(G_paper, p_attrs, "Referensi bersama")

        st.markdown("#### Pasangan Paper Terkuat")
        st.dataframe(df_paper_edges, use_container_width=True, hide_index=True)
    else:
        st.info("Belum ada pasangan paper yang memenuhi ambang. Turunkan nilai s di sidebar.")

# --- TAB 4: DATASET PAPER & REFERENSI ---
with tab4:
    st.subheader("Daftar Paper Hasil Pencarian Scopus")
    cols_show = [c for c in ["title", "authors", "year", "journal", "doi"] if c in df_papers.columns]
    st.dataframe(df_papers[cols_show], use_container_width=True, hide_index=True)

    st.subheader("Sampel Hasil Ekstraksi Referensi (Paper → Referensi)")
    st.dataframe(df_refs.head(100), use_container_width=True, hide_index=True)