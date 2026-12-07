TAHUN_MULAI = 2020
TAHUN_AKHIR = 2026

SCOPUS = (
    'TITLE-ABS-KEY(("nutritional status" OR "malnutrition" OR "stunting" OR "wasting" '
    'OR "underweight" OR "undernutrition") '
    'AND ("toddler*" OR "child*" OR "under-five" OR "under five" OR "preschool*") '
    'AND ("XGBoost" OR "extreme gradient boosting" OR "gradient boosting" '
    'OR "machine learning" OR "multiclass classification") '
    'AND ("imbalanced" OR "class imbalance" OR "cost-sensitive" OR "class weight*" '
    'OR "bayesian optimization" OR "hyperparameter*")) '
    'AND (DOCTYPE(ar) OR DOCTYPE(cp)) AND LANGUAGE(english)'
)

WOS = (
    'TS=("nutritional status" OR "malnutrition" OR "stunting" OR "wasting" '
    'OR "underweight" OR "undernutrition") '
    'AND TS=(toddler* OR child* OR "under-five" OR "under five" OR preschool*) '
    'AND TS=("XGBoost" OR "extreme gradient boosting" OR "gradient boosting" '
    'OR "machine learning" OR "multiclass classification") '
    'AND TS=(imbalanced OR "class imbalance" OR "cost-sensitive" OR "class weight*" '
    'OR "bayesian optimization" OR hyperparameter*)'
)

SCIENCEDIRECT = [
    {
        "title": (
            '"nutritional status" OR "malnutrition" OR "stunting" OR "wasting" '
            'OR "underweight" OR "undernutrition"'
        ),
        "qs": (
            '("child" OR "children" OR "toddler" OR "under-five") AND '
            '("XGBoost" OR "gradient boosting" OR "machine learning") AND '
            '("imbalanced" OR "cost-sensitive" OR "bayesian optimization" OR "hyperparameter")'
        ),
    },
]
