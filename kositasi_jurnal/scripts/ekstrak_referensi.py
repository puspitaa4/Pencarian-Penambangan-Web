import time
from pathlib import Path
import pandas as pd
import requests

INPUT_CSV = Path("kositasi_jurnal/data/hasil_gabungan.csv")
OUTPUT_REFS = Path("kositasi_jurnal/data/referensi_paper.csv")
OUTPUT_META = Path("kositasi_jurnal/data/metadata_referensi.csv")

OPENALEX_URL = "https://api.openalex.org/works"
HEADERS = {"User-Agent": "SLR-CoCitation/1.0 (mailto:dinaaa.puspitasari4@gmail.com)"}


def main():
    df = pd.read_csv(INPUT_CSV)
    df_doi = df[df["doi"].notna() & (df["doi"].astype(str).str.strip() != "")].copy()
    print(f"Total paper di dataset: {len(df)} | Memiliki DOI: {len(df_doi)}")

    rows = []

    # 1. Ambil daftar referenced_works untuk tiap paper berdasarkan DOI (batch 50)
    records = df_doi.to_dict("records")
    for i in range(0, len(records), 50):
        batch = records[i : i + 50]
        dois = "|".join(str(r["doi"]).strip().lower() for r in batch)
        params = {
            "filter": f"doi:{dois}",
            "per-page": 50,
            "select": "id,doi,title,publication_year,referenced_works",
        }
        resp = requests.get(OPENALEX_URL, params=params, headers=HEADERS, timeout=30)
        if resp.status_code != 200:
            print(f"Batch {i} gagal: HTTP {resp.status_code}")
            continue

        for work in resp.json().get("results", []):
            p_id = work.get("id", "").split("/")[-1]
            p_doi = (work.get("doi") or "").replace("https://doi.org/", "").lower()
            p_title = work.get("title") or "Tanpa Judul"
            p_year = work.get("publication_year") or ""
            refs = [r.split("/")[-1] for r in (work.get("referenced_works") or [])]

            for ref_id in refs:
                rows.append({
                    "paper_id": p_id,
                    "paper_doi": p_doi,
                    "paper_title": p_title,
                    "paper_year": p_year,
                    "ref_id": ref_id,
                })
        time.sleep(0.2)

    df_refs = pd.DataFrame(rows).drop_duplicates()
    df_refs.to_csv(OUTPUT_REFS, index=False, encoding="utf-8-sig")
    print(f"Berhasil mengekstrak {len(df_refs)} relasi sitasi dari {df_refs['paper_id'].nunique()} paper.")

    # 2. Ambil metadata (judul, jurnal, tahun) untuk referensi yang dikutip >= 2 kali
    ref_counts = df_refs["ref_id"].value_counts()
    top_refs = ref_counts[ref_counts >= 2].index.tolist()
    print(f"Mengambil metadata untuk {len(top_refs)} referensi yang dikutip >= 2 kali...")

    meta_rows = []
    for i in range(0, len(top_refs), 50):
        batch = top_refs[i : i + 50]
        params = {
            "filter": f"openalex:{'|'.join(batch)}",
            "per-page": 50,
            "select": "id,title,publication_year,primary_location",
        }
        resp = requests.get(OPENALEX_URL, params=params, headers=HEADERS, timeout=30)
        if resp.status_code == 200:
            for w in resp.json().get("results", []):
                wid = w.get("id", "").split("/")[-1]
                loc = w.get("primary_location") or {}
                src = loc.get("source") or {}
                meta_rows.append({
                    "ref_id": wid,
                    "ref_title": w.get("title") or wid,
                    "ref_year": w.get("publication_year") or "",
                    "ref_journal": src.get("display_name") or "Tidak diketahui",
                })
        time.sleep(0.2)

    df_meta = pd.DataFrame(meta_rows)
    df_meta.to_csv(OUTPUT_META, index=False, encoding="utf-8-sig")
    print(f"Selesai! File tersimpan di {OUTPUT_REFS} dan {OUTPUT_META}")


if __name__ == "__main__":
    main()