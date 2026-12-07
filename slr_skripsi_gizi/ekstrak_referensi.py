import csv
import re
import time
from collections import Counter
from pathlib import Path
import requests

INPUT_CSV = Path("hasil_slr/hasil_gabungan.csv")
OUT_EDGES = Path("hasil_slr/referensi_edges.csv")
OUT_SUMMARY = Path("hasil_slr/ringkasan_referensi.csv")
EMAIL = "dinaaa.puspitasari4@gmail.com"
OPENALEX_URL = "https://api.openalex.org/works"


def norm_doi(doi):
    if not doi:
        return ""
    doi = doi.strip().lower()
    return re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", doi)


def short_id(oa_url):
    return (oa_url or "").replace("https://openalex.org/", "").strip()


def fetch_batch(session, filter_str, select_fields):
    params = {
        "filter": filter_str,
        "per-page": 50,
        "select": select_fields,
        "mailto": EMAIL,
    }
    for attempt in range(4):
        r = session.get(OPENALEX_URL, params=params, timeout=60)
        if r.status_code == 200:
            time.sleep(0.15)
            return r.json().get("results", [])
        time.sleep(2 ** attempt)
    return []


def main():
    # 1. Baca daftar jurnal dari hasil_gabungan.csv
    with open(INPUT_CSV, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    doi_rows = [r for r in rows if norm_doi(r.get("doi"))]
    print(f"Total artikel di CSV: {len(rows)} | Memiliki DOI: {len(doi_rows)}")

    session = requests.Session()
    session.headers["User-Agent"] = f"skripsi-slr/1.0 (mailto:{EMAIL})"

    # 2. Ambil daftar referensi (referenced_works) untuk tiap artikel
    source_works = {}
    for i in range(0, len(doi_rows), 50):
        batch = doi_rows[i:i + 50]
        dois = "|".join(norm_doi(r["doi"]) for r in batch)
        results = fetch_batch(
            session,
            f"doi:{dois}",
            "id,doi,title,publication_year,referenced_works",
        )
        for w in results:
            d = norm_doi(w.get("doi"))
            source_works[d] = w

    edges_raw = []
    all_ref_ids = set()
    artikel_punya_ref = 0

    for idx, r in enumerate(doi_rows, start=1):
        d = norm_doi(r["doi"])
        w = source_works.get(d)
        if not w:
            continue
        refs = [short_id(u) for u in (w.get("referenced_works") or []) if u]
        if refs:
            artikel_punya_ref += 1
        src_id = f"ART{idx:02d}"
        for ref_id in refs:
            all_ref_ids.add(ref_id)
            edges_raw.append({
                "source_code": src_id,
                "source_oa_id": short_id(w.get("id")),
                "source_doi": d,
                "source_title": r.get("title", ""),
                "source_year": r.get("year", ""),
                "ref_oa_id": ref_id,
            })

    print(f"Artikel dengan data referensi: {artikel_punya_ref}/{len(doi_rows)}")
    print(f"Total relasi sitasi (edges)  : {len(edges_raw)}")
    print(f"Total referensi unik         : {len(all_ref_ids)}")

    # 3. Ambil judul & tahun untuk setiap referensi unik (batch per 50 ID)
    ref_list = sorted(all_ref_ids)
    ref_meta = {}
    print("Mengambil detail judul & tahun referensi dari OpenAlex...")
    for i in range(0, len(ref_list), 50):
        batch_ids = "|".join(ref_list[i:i + 50])
        results = fetch_batch(
            session,
            f"openalex:{batch_ids}",
            "id,doi,title,publication_year",
        )
        for w in results:
            rid = short_id(w.get("id"))
            ref_meta[rid] = {
                "ref_title": w.get("title") or "(Tanpa Judul)",
                "ref_year": w.get("publication_year") or "",
                "ref_doi": norm_doi(w.get("doi")),
            }
        if (i // 50 + 1) % 10 == 0 or i + 50 >= len(ref_list):
            print(f"  Progres: {min(i + 50, len(ref_list))}/{len(ref_list)} referensi")

    # 4. Gabungkan dan simpan ke referensi_edges.csv
    final_edges = []
    ref_counter = Counter()
    for e in edges_raw:
        meta = ref_meta.get(e["ref_oa_id"], {"ref_title": "", "ref_year": "", "ref_doi": ""})
        row = {**e, **meta}
        final_edges.append(row)
        ref_counter[e["ref_oa_id"]] += 1

    edge_fields = [
        "source_code", "source_oa_id", "source_doi", "source_title", "source_year",
        "ref_oa_id", "ref_title", "ref_year", "ref_doi"
    ]
    with open(OUT_EDGES, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=edge_fields)
        w.writeheader()
        w.writerows(final_edges)

    # 5. Simpan ringkasan referensi paling sering dikutip
    summary_rows = []
    for rid, count in ref_counter.most_common():
        meta = ref_meta.get(rid, {"ref_title": "", "ref_year": "", "ref_doi": ""})
        summary_rows.append({
            "ref_oa_id": rid,
            "jumlah_pengutip": count,
            "ref_year": meta["ref_year"],
            "ref_title": meta["ref_title"],
            "ref_doi": meta["ref_doi"],
        })

    with open(OUT_SUMMARY, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["ref_oa_id", "jumlah_pengutip", "ref_year", "ref_title", "ref_doi"])
        w.writeheader()
        w.writerows(summary_rows)

    print("\nSELESAI!")
    print(f"  File edge graf   : {OUT_EDGES}")
    print(f"  Ringkasan sitasi : {OUT_SUMMARY}")
    print("\nTop 5 referensi paling sering dikutip oleh 53 jurnal:")
    for row in summary_rows[:5]:
        print(f"  [{row['jumlah_pengutip']}x] ({row['ref_year']}) {row['ref_title'][:80]}")


if __name__ == "__main__":
    main()
