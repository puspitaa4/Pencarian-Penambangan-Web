import ipaddress
import socket
import time
from collections import deque
from urllib.parse import urldefrag, urljoin, urlparse
from urllib.robotparser import RobotFileParser

import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd
import requests
import streamlit as st
from bs4 import BeautifulSoup


# =====================================================
# 1. KONFIGURASI HALAMAN
# =====================================================

st.set_page_config(
    page_title="Web Crawling & PageRank",
    page_icon="🌐",
    layout="wide",
)

USER_AGENT = (
    "Mozilla/5.0 (compatible; AcademicWebCrawler/1.0; "
    "+https://example.edu)"
)
REQUEST_DELAY = 1.0
REQUEST_TIMEOUT = 15


# =====================================================
# 2. VALIDASI IP PUBLIK & NORMALISASI URL
# =====================================================

def is_public_host(hostname: str) -> bool:
    """Menolak localhost dan alamat IP privat/nonpublik."""
    try:
        infos = socket.getaddrinfo(hostname, None)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if not ip.is_global:
                return False
        return True
    except (socket.gaierror, ValueError):
        return False


def normalize_url(url: str, allowed_host: str):
    if not url:
        return None

    url, _ = urldefrag(url.strip())
    parsed = urlparse(url)

    if parsed.scheme.lower() not in ("http", "https"):
        return None
    if not parsed.hostname:
        return None
    if parsed.hostname.lower() != allowed_host.lower():
        return None
    if parsed.username or parsed.password:
        return None

    clean_url = parsed._replace(
        scheme=parsed.scheme.lower(),
        netloc=parsed.netloc.lower(),
        path=parsed.path or "/",
        fragment="",
    )
    result = clean_url.geturl()

    if result.endswith("/") and clean_url.path != "/":
        result = result.rstrip("/")

    return result


def load_robots(session: requests.Session, base_url: str):
    robots_url = urljoin(base_url, "/robots.txt")
    parser = RobotFileParser()
    parser.set_url(robots_url)

    try:
        resp = session.get(robots_url, timeout=REQUEST_TIMEOUT)
        if resp.status_code == 200:
            parser.parse(resp.text.splitlines())
            return parser
    except requests.RequestException:
        pass
    return None


def extract_links(soup: BeautifulSoup, current_url: str, allowed_host: str):
    links = set()
    for tag in soup.find_all("a", href=True):
        href = tag.get("href", "").strip()
        if not href or href.startswith(("javascript:", "mailto:", "tel:")):
            continue
        absolute = urljoin(current_url, href)
        normalized = normalize_url(absolute, allowed_host)
        if normalized:
            links.add(normalized)
    return links


# =====================================================
# 3. CRAWLER BFS & ANALISIS PAGERANK
# =====================================================

def run_crawler(seed_url: str, max_pages: int, max_depth: int):
    # Ambil hanya token URL pertama jika user tidak sengaja menempel teks tambahan
    seed_url = seed_url.strip().split()[0]
    parsed_seed = urlparse(seed_url)

    if parsed_seed.scheme.lower() not in ("http", "https") or not parsed_seed.hostname:
        raise ValueError("Format URL tidak valid. Gunakan awalan http:// atau https://.")

    allowed_host = parsed_seed.hostname.lower()
    if not is_public_host(allowed_host):
        raise PermissionError("Alamat IP nonpublik atau localhost tidak diizinkan.")

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    robots = load_robots(session, seed_url)
    normalized_seed = normalize_url(seed_url, allowed_host)

    if robots and not robots.can_fetch(USER_AGENT, normalized_seed):
        raise PermissionError("URL awal tidak diizinkan oleh robots.txt.")

    queue = deque([(normalized_seed, 0)])
    queued = {normalized_seed}
    visited = set()

    crawled_pages = {}
    edges_set = set()

    progress = st.progress(0)
    status_text = st.empty()

    while queue and len(crawled_pages) < max_pages:
        current_url, depth = queue.popleft()

        if current_url in visited:
            continue
        visited.add(current_url)

        if robots and not robots.can_fetch(USER_AGENT, current_url):
            continue

        try:
            status_text.caption(
                f"Mengunjungi ({len(crawled_pages) + 1}/{max_pages}): {current_url}"
            )
            response = session.get(
                current_url,
                timeout=REQUEST_TIMEOUT,
                allow_redirects=True,
            )

            if response.status_code != 200:
                continue

            content_type = response.headers.get("Content-Type", "").lower()
            if "text/html" not in content_type:
                continue

            page_url = normalize_url(response.url, allowed_host)
            if not page_url or page_url in crawled_pages:
                continue

            soup = BeautifulSoup(response.text, "html.parser")
            title_tag = soup.find("title")
            title = title_tag.get_text(strip=True) if title_tag else "Tanpa Judul"

            crawled_pages[page_url] = {
                "url": page_url,
                "title": title,
                "depth": depth,
            }

            links = extract_links(soup, page_url, allowed_host)
            for link in links:
                edges_set.add((page_url, link))
                if depth < max_depth and link not in visited and link not in queued:
                    queue.append((link, depth + 1))
                    queued.add(link)

        except requests.RequestException:
            continue

        progress.progress(min(len(crawled_pages) / max_pages, 1.0))
        time.sleep(REQUEST_DELAY)

    progress.empty()
    status_text.empty()

    return crawled_pages, edges_set


def build_graph_and_pagerank(crawled_pages: dict, edges_set: set):
    G = nx.DiGraph()
    crawled_urls = set(crawled_pages.keys())

    for url, info in crawled_pages.items():
        G.add_node(url, title=info["title"], depth=info["depth"])

    valid_edges = [
        (src, dst)
        for src, dst in edges_set
        if src in crawled_urls and dst in crawled_urls
    ]
    G.add_edges_from(valid_edges)

    if G.number_of_nodes() > 0:
        scores = nx.pagerank(G, alpha=0.85, max_iter=100, tol=1e-6)
    else:
        scores = {}

    df_rank = pd.DataFrame(
        [{"URL": url, "PageRank": score} for url, score in scores.items()]
    )

    if not df_rank.empty:
        df_rank = df_rank.sort_values(by="PageRank", ascending=False).reset_index(drop=True)
        df_rank.insert(0, "Peringkat", range(1, len(df_rank) + 1))

    return G, df_rank, scores


def format_node_label(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.hostname or ""
    path = parsed.path or "/"
    if len(path) > 22:
        path = path[:19] + "..."
    return f"{host}\n{path}"


# =====================================================
# 4. ANTARMUKA UTAMA
# =====================================================

st.title("Web Crawling dan Analisis PageRank")
st.write(
    "Telusuri halaman dan tautan internal suatu website, "
    "visualisasikan graf berarahnya, lalu urutkan halaman berdasarkan PageRank."
)

st.info(
    "Crawler hanya mengikuti hostname yang sama dengan URL awal, mematuhi robots.txt, "
    "membatasi hingga 100 halaman, memberi jeda 1 detik antar permintaan, "
    "dan menolak alamat IP nonpublik."
)

with st.expander("Cara kerja crawling dan PageRank", expanded=True):
    st.markdown(
        """
- **Vertex** adalah URL halaman; **sisi berarah** menunjukkan tautan dari halaman asal menuju halaman tujuan.
- Crawler memakai *breadth-first search* (BFS), dimulai dari URL awal. Hanya tautan pada hostname yang sama yang dimasukkan ke graf.
- PageRank memberi skor lebih tinggi pada halaman yang menerima tautan dari halaman lain yang juga memiliki skor tinggi. Skor dihitung berulang dengan damping factor `d = 0.85` sampai stabil.
- Halaman tanpa tautan keluar membagikan skornya rata ke seluruh vertex. Jumlah skor PageRank seluruh vertex mendekati `1`.
- **Jumlah halaman berhasil di-crawl** dapat lebih kecil daripada jumlah vertex: halaman mungkin ditemukan, tetapi belum diambil karena batas kedalaman, batas jumlah halaman, atau `robots.txt`.
        """
    )

with st.form("crawler_form"):
    seed_url = st.text_input(
        "URL awal",
        value="https://www.cnnindonesia.com/",
        help="Masukkan URL lengkap dengan http:// atau https://",
    )

    col_left, col_right = st.columns(2)
    with col_left:
        max_pages = st.slider("Maksimum halaman", min_value=1, max_value=100, value=30)
    with col_right:
        max_depth = st.slider("Kedalaman maksimum", min_value=1, max_value=5, value=3)

    submitted = st.form_submit_button(
        "Mulai crawling dan hitung PageRank",
        type="primary",
        use_container_width=True,
    )

if submitted:
    try:
        with st.spinner("Sedang melakukan crawling dan menghitung PageRank..."):
            crawled_pages, edges_set = run_crawler(seed_url, max_pages, max_depth)
            G, df_rank, scores = build_graph_and_pagerank(crawled_pages, edges_set)

        st.session_state["crawl_result"] = {
            "crawled_count": len(crawled_pages),
            "vertex_count": G.number_of_nodes(),
            "edge_count": G.number_of_edges(),
            "df_rank": df_rank,
            "graph": G,
            "scores": scores,
        }
    except Exception as e:
        st.error(f"Terjadi kesalahan: {e}")


# =====================================================
# 5. HASIL ANALISIS
# =====================================================

if "crawl_result" in st.session_state:
    res = st.session_state["crawl_result"]
    G = res["graph"]
    df_rank = res["df_rank"]
    scores = res["scores"]

    m1, m2, m3 = st.columns(3)
    m1.metric("Halaman berhasil di-crawl", res["crawled_count"])
    m2.metric("Vertex dalam graf", res["vertex_count"])
    m3.metric("Tautan internal", res["edge_count"])

    st.subheader("Peringkat PageRank")
    if not df_rank.empty:
        st.dataframe(
            df_rank.style.format({"PageRank": "{:.4f}"}),
            use_container_width=True,
            hide_index=True,
        )
        st.download_button(
            "Unduh hasil PageRank (CSV)",
            data=df_rank.to_csv(index=False).encode("utf-8-sig"),
            file_name="hasil_pagerank.csv",
            mime="text/csv",
        )
    else:
        st.warning("Tidak ada halaman yang berhasil di-crawl.")

    st.subheader("Graf tautan")
    st.caption("Ukuran dan warna vertex merepresentasikan nilai PageRank.")

    if G.number_of_nodes() > 0:
        pos = nx.spring_layout(G, seed=42, k=1.2)
        node_colors = [scores[n] for n in G.nodes()]
        node_sizes = [600 + scores[n] * 18000 for n in G.nodes()]
        labels = {n: format_node_label(n) for n in G.nodes()}

        fig, ax = plt.subplots(figsize=(15, 10), facecolor="white")
        ax.set_facecolor("white")

        nx.draw_networkx_edges(
            G,
            pos,
            arrows=True,
            arrowsize=12,
            edge_color="#999999",
            alpha=0.55,
            connectionstyle="arc3,rad=0.05",
            ax=ax,
        )
        nx.draw_networkx_nodes(
            G,
            pos,
            node_size=node_sizes,
            node_color=node_colors,
            cmap=plt.cm.viridis,
            edgecolors="#333333",
            linewidths=0.8,
            ax=ax,
        )
        nx.draw_networkx_labels(
            G,
            pos,
            labels=labels,
            font_size=7,
            font_color="#111111",
            ax=ax,
        )

        ax.axis("off")
        plt.tight_layout()
        st.pyplot(fig, use_container_width=True)
        plt.close(fig)