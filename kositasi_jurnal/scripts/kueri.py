TAHUN_MULAI = 2019
TAHUN_AKHIR = 2026

# Kueri Scopus (TITLE-ABS-KEY)
SCOPUS = (
    'TITLE-ABS-KEY(('
    '"nutritional status" OR "stunting" OR "wasting" OR "underweight" OR "malnutrition"'
    ') AND ('
    '"toddler*" OR "under-five" OR "under five" OR "children" OR "child" OR "infant"'
    ') AND ('
    '"XGBoost" OR "extreme gradient boosting" OR "gradient boosting"'
    ') AND ('
    '"classification" OR "multiclass" OR "multi-class" OR "cost-sensitive" '
    'OR "imbalanced" OR "bayesian optimization" OR "hyperparameter"'
    ')) AND (DOCTYPE(ar) OR DOCTYPE(cp)) AND LANGUAGE(english)'
)

# Kueri Web of Science (TS = Topic)
WOS = (
    'TS=("nutritional status" OR stunting OR wasting OR underweight OR malnutrition) '
    'AND TS=(toddler* OR "under-five" OR "under five" OR children OR child OR infant) '
    'AND TS=(XGBoost OR "extreme gradient boosting" OR "gradient boosting") '
    'AND TS=(classification OR multiclass OR "multi-class" OR "cost-sensitive" '
    'OR imbalanced OR "bayesian optimization" OR hyperparameter)'
)

SCIENCEDIRECT = []