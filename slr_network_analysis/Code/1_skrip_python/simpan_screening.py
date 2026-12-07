import csv
from pathlib import Path

BASE = Path("hasil_slr")
MASTER = BASE / "metadata" / "master_artikel.csv"

DECISIONS = {
    "ART01": ("Excluded", "Judul", "EC1", "Domain banjir perkotaan (bukan pertanian/perkebunan)"),
    "ART02": ("Included", "Abstrak", "IC1-IC3", "Crop classification multitemporal Sentinel-2 & Landsat-8, CNN-Transformer"),
    "ART03": ("Included", "Abstrak", "IC1-IC3", "Cultivated land mapping time series Sentinel-2, Random Forest (OA >90%)"),
    "ART04": ("Included", "Abstrak", "IC1-IC3", "Crop type mapping HLS, cloud masking + gap filling, RF (OA 96.62%)"),
    "ART05": ("Excluded", "Judul", "EC1", "Domain taman nasional / konservasi non-pertanian"),
    "ART06": ("Included", "Abstrak", "IC1-IC3", "Tea plantations multitemporal Sentinel-2, R-CNN (OA 95.3%)"),
    "ART07": ("Included", "Abstrak", "IC1-IC3", "LULC pertanian LPIS Sentinel-2, cloud masking & interpolasi temporal (OA 92.2%)"),
    "ART08": ("Excluded", "Judul", "EC1", "Domain mangrove (bukan pertanian/perkebunan)"),
    "ART09": ("Excluded", "Judul", "EC1", "Domain badan air & banjir"),
    "ART10": ("Excluded", "Judul", "EC1", "Domain terumbu karang"),
    "ART11": ("Excluded", "Judul", "EC3", "Artikel review/survei, bukan studi eksperimental"),
    "ART12": ("Excluded", "Judul", "EC1", "Domain musiman salju pegunungan"),
    "ART13": ("Included", "Abstrak", "IC1-IC3", "LULC plantations & fallow land Landsat-8/S1/S2, progressive cloud masking, CNN-RF"),
    "ART14": ("Excluded", "Judul", "EC2", "Citra UAV untuk klasifikasi penyakit tanaman, bukan satelit LULC"),
    "ART15": ("Excluded", "Judul", "EC2", "Citra UAV untuk estimasi LAI, bukan satelit LULC"),
    "ART16": ("Included", "Abstrak", "IC1-IC3", "Agricultural LULC Nile Delta fusi Sentinel-1 & Sentinel-2, XGB/RF/LSTM (OA 94.4%)"),
    "ART17": ("Excluded", "Judul", "EC1", "Domain klasifikasi tekstur tanah, bukan LULC tanaman/perkebunan"),
    "ART18": ("Excluded", "Judul", "EC1", "Domain segmentasi plume metana"),
    "ART19": ("Included", "Abstrak", "IC1-IC3", "Vegetation/crops LULC Sentinel-2, adaptive cloud masking CNN + U-Net++"),
    "ART20": ("Excluded", "Judul", "EC1", "Domain inventarisasi spesies pohon hutan"),
    "ART21": ("Excluded", "Abstrak", "EC2", "Fokus fusi & restorasi citra umum (STCAFormer), bukan klasifikasi LULC pertanian"),
    "ART22": ("Excluded", "Abstrak", "EC2", "Segmentasi objek urban & bangunan Mask R-CNN, tanpa konteks pertanian/awan"),
    "ART23": ("Excluded", "Judul", "EC1", "Domain ekstraksi badan air sungai"),
    "ART24": ("Included", "Abstrak", "IC1-IC3", "Winter wheat mapping rekonstruksi 5-day Sentinel-2 NDVI + GPM, CNN-LSTM (OA >=90%)"),
    "ART25": ("Excluded", "Judul", "EC2", "Prediksi panen berbasis IoT, bukan klasifikasi citra satelit"),
    "ART26": ("Included", "Abstrak", "IC1-IC3", "Rice mapping fusi Sentinel-1 SAR & Sentinel-2 optik, MMDFRNet (F1 0.9252)"),
    "ART27": ("Excluded", "Judul", "EC1", "Domain deteksi kebakaran hutan"),
    "ART28": ("Excluded", "Judul", "EC2", "Citra UAV untuk kesehatan pohon palem, bukan satelit LULC"),
    "ART29": ("Included", "Abstrak", "IC1-IC3", "Coffee plantation Sentinel-2 time series, cloud masking & compositing (OA 92-94%)"),
    "ART30": ("Excluded", "Judul", "EC1", "Domain ekstraksi badan air"),
    "ART31": ("Excluded", "Judul", "EC2", "Citra UAV untuk deteksi kepala bunga matahari & estimasi panen"),
    "ART32": ("Excluded", "Judul", "EC1", "Domain ekstraksi badan air"),
    "ART33": ("Excluded", "Judul", "EC1", "Domain deteksi & keparahan kebakaran hutan"),
    "ART34": ("Excluded", "Judul", "EC3", "Artikel review/survei, bukan studi eksperimental"),
}

with open(MASTER, encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

screening_rows = []
final_rows = []
counts = {"Included": 0, "EC1": 0, "EC2": 0, "EC3": 0}

for r in rows:
    aid = r["article_id"]
    status, tahap, kode, alasan = DECISIONS[aid]
    out = dict(r)
    out["status_screening"] = status
    out["tahap_keputusan"] = tahap
    out["kode_kriteria"] = kode
    out["alasan_keputusan"] = alasan
    screening_rows.append(out)
    if status == "Included":
        counts["Included"] += 1
        final_rows.append(out)
    else:
        counts[kode] += 1

with open(BASE / "screening_hasil.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(screening_rows[0].keys()))
    w.writeheader()
    w.writerows(screening_rows)

final_cols = ["article_id", "year", "title", "authors", "journal", "doi", "doi_url", "status_pdf", "alasan_pdf", "alasan_keputusan"]
with open(BASE / "artikel_final_11.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=final_cols, extrasaction="ignore")
    w.writeheader()
    w.writerows(final_rows)

prisma_rows = [
    {"tahap": "Identification - Scopus", "jumlah": len(rows)},
    {"tahap": "Identification - ScienceDirect (HTTP 401)", "jumlah": 0},
    {"tahap": "Identification - Web of Science (Pending)", "jumlah": 0},
    {"tahap": "Duplicates removed", "jumlah": 0},
    {"tahap": "Records screened (Title & Abstract)", "jumlah": len(rows)},
    {"tahap": "Excluded - Total", "jumlah": len(rows) - counts["Included"]},
    {"tahap": "Excluded - EC1 (Non-agricultural domain)", "jumlah": counts["EC1"]},
    {"tahap": "Excluded - EC2 (Non-satellite LULC / UAV / IoT / General)", "jumlah": counts["EC2"]},
    {"tahap": "Excluded - EC3 (Review / Survey paper)", "jumlah": counts["EC3"]},
    {"tahap": "Studies included in SLR", "jumlah": counts["Included"]},
]
with open(BASE / "prisma_summary.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=["tahap", "jumlah"])
    w.writeheader()
    w.writerows(prisma_rows)

print("=== FILE SCREENING & PRISMA BERHASIL DIBUAT ===")
for p in prisma_rows:
    print(f"{p['tahap']:58s}: {p['jumlah']}")
print("\nDaftar 11 Artikel Final & Status PDF:")
for x in final_rows:
    print(f"- {x['article_id']} ({x['year']}) | PDF: {x['status_pdf']:8s} | {x['doi_url']}")
