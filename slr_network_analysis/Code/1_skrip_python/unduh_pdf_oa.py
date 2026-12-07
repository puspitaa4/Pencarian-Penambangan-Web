import csv
import os
import re
import time
from pathlib import Path
import requests

BASE = Path("hasil_slr")
INPUT_CSV = BASE / "hasil_gabungan.csv"
DIR_META = BASE / "metadata"
DIR_OK = BASE / "pdf_berhasil"
DIR_FAIL = BASE / "pdf_gagal"

for d in (DIR_META, DIR_OK, DIR_FAIL):
    d.mkdir(parents=True, exist_ok=True)

EMAIL = os.environ.get("OPENALEX_EMAIL", "")
HEADERS = {"User-Agent": f"SLR-Student-Helper/1.0 (mailto:{EMAIL})" if EMAIL else "SLR-Student-Helper/1.0"}

with open(INPUT_CSV, encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

master_rows = []
gagal_rows = []
ok_count = 0

for idx, r in enumerate(rows, 1):
    art_id = f"ART{idx:02d}"
    doi = (r.get("doi") or "").strip()
    year = (r.get("year") or "0000").strip()
    title = (r.get("title") or "").strip()
    has_abs = "Ya" if (r.get("abstract") or "").strip() else "Tidak"
    doi_url = f"https://doi.org/{doi}" if doi else ""

    status = "gagal"
    alasan = ""
    nama_file = ""
    oa_url = ""

    if not doi:
        alasan = "Tidak memiliki DOI"
    else:
        try:
            api_url = f"https://api.openalex.org/works/https://doi.org/{doi}"
            params = {"mailto": EMAIL} if EMAIL else {}
            resp = requests.get(api_url, params=params, headers=HEADERS, timeout=20)
            if resp.status_code == 200:
                data = resp.json()
                best_oa = data.get("best_oa_location") or {}
                pdf_url = best_oa.get("pdf_url") or ""
                oa_url = best_oa.get("landing_page_url") or (data.get("open_access") or {}).get("oa_url") or ""

                if pdf_url:
                    pdf_resp = requests.get(pdf_url, headers=HEADERS, timeout=30, allow_redirects=True)
                    if pdf_resp.status_code == 200 and pdf_resp.content[:4] == b"%PDF":
                        safe_doi = re.sub(r"[^A-Za-z0-9._-]", "_", doi)
                        nama_file = f"{art_id}_{year}_{safe_doi}.pdf"
                        (DIR_OK / nama_file).write_bytes(pdf_resp.content)
                        status = "berhasil"
                        alasan = "Open Access PDF resmi"
                        ok_count += 1
                    else:
                        alasan = f"Tautan OA bukan PDF langsung / ditolak server (HTTP {pdf_resp.status_code})"
                else:
                    alasan = "Bukan Open Access / perlu akses institusi (paywall)"
            else:
                alasan = f"DOI tidak ditemukan di OpenAlex (HTTP {resp.status_code})"
        except Exception as e:
            alasan = f"Gagal koneksi: {type(e).__name__}"
        time.sleep(0.3)

    row_out = dict(r)
    row_out["article_id"] = art_id
    row_out["ada_abstrak"] = has_abs
    row_out["status_pdf"] = status
    row_out["file_pdf"] = nama_file
    row_out["alasan_pdf"] = alasan
    row_out["doi_url"] = doi_url
    row_out["oa_url"] = oa_url
    master_rows.append(row_out)

    if status != "berhasil":
        gagal_rows.append({
            "article_id": art_id,
            "year": year,
            "title": title,
            "journal": r.get("journal", ""),
            "doi": doi,
            "doi_url": doi_url,
            "oa_url": oa_url,
            "ada_abstrak": has_abs,
            "alasan": alasan,
        })
    print(f"[{art_id}] {status.upper():8s} | {alasan}")

with open(DIR_META / "master_artikel.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(master_rows[0].keys()))
    w.writeheader()
    w.writerows(master_rows)

with open(DIR_FAIL / "daftar_pdf_gagal.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=["article_id", "year", "title", "journal", "doi", "doi_url", "oa_url", "ada_abstrak", "alasan"])
    w.writeheader()
    w.writerows(gagal_rows)

print("\n=== RINGKASAN TAHAP 5 ===")
print(f"Total artikel        : {len(rows)}")
print(f"PDF berhasil diunduh : {ok_count} (folder: hasil_slr/pdf_berhasil/)")
print(f"PDF belum tersedia   : {len(gagal_rows)} (daftar: hasil_slr/pdf_gagal/daftar_pdf_gagal.csv)")
print(f"Tanpa DOI            : {sum(1 for x in master_rows if not x['doi'])}")
print(f"Abstrak masih kosong : {sum(1 for x in master_rows if x['ada_abstrak'] == 'Tidak')}")
