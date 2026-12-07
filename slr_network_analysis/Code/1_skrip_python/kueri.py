TAHUN_MULAI = 2016
TAHUN_AKHIR = 2026

# --- Scopus: Terjemahan utuh Kata Kunci baru.txt (Pilot Search) ---
SCOPUS = (
    'TITLE-ABS-KEY('
    '("Sentinel-2" OR "multispectral imagery" OR "optical satellite data" OR "agricultural fields") '
    'AND ("cloud removal" OR "cloud reconstruction" OR "gap-filling" OR "deep learning" OR "CNN" OR "GAN" OR "Transformer") '
    'AND ("traditional methods" OR "cloud masking" OR "without cloud removal" OR "statistical methods") '
    'AND ("classification accuracy" OR "Overall Accuracy" OR "OA" OR "F1-Score" OR "Kappa coefficient" OR "performance improvement") '
    'AND ("agricultural land cover classification" OR "crop type mapping" OR "precision agriculture" OR "remote sensing")'
    ') AND (DOCTYPE(ar) OR DOCTYPE(cp)) AND LANGUAGE(english)'
)

# --- Web of Science (TS = Topic): Siap dipakai saat API key WoS aktif ---
WOS = (
    'TS=("Sentinel-2" OR "multispectral imagery" OR "optical satellite data" OR "agricultural fields") '
    'AND TS=("cloud removal" OR "cloud reconstruction" OR "gap-filling" OR "deep learning" OR "CNN" OR "GAN" OR "Transformer") '
    'AND TS=("traditional methods" OR "cloud masking" OR "without cloud removal" OR "statistical methods") '
    'AND TS=("classification accuracy" OR "Overall Accuracy" OR "OA" OR "F1-Score" OR "Kappa coefficient" OR "performance improvement") '
    'AND TS=("agricultural land cover classification" OR "crop type mapping" OR "precision agriculture" OR "remote sensing")'
)

# --- ScienceDirect: field "title" dan "qs" (maks 250 karakter & maks 8 operator Boolean) ---
SCIENCEDIRECT = [
    {
        "title": (
            '"Sentinel-2" OR "multispectral" OR "cloud removal" OR "cloud reconstruction" '
            'OR "cloud masking" OR "agricultural land cover" OR "crop type mapping" OR "precision agriculture"'
        ),
        "qs": (
            '("cloud removal" OR "cloud reconstruction" OR "gap-filling") '
            'AND ("deep learning" OR CNN) '
            'AND ("cloud masking" OR "traditional methods") '
            'AND ("Overall Accuracy" OR "F1-Score")'
        ),
    },
]
