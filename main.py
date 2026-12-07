import streamlit as st

st.set_page_config(
    page_title="Web Mining — Crawling & Ko-Sitasi",
    page_icon="📚",
    layout="wide",
)

pg = st.navigation([
    st.Page("crawling/app.py", title="Web Crawling & PageRank", icon="🌐", url_path="crawling"),
    st.Page("kositasi_jurnal/app.py", title="Analisis Sitasi & Ko-Sitasi", icon="📚", url_path="kositasi"),
])
pg.run()
