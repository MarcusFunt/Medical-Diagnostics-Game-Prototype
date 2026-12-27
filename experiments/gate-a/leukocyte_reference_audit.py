"""Descriptive baseline comparison with one independent adult CBC cohort.

Abbas et al., J Blood Med 2024, doi:10.2147/JBM.S488050, Table 2
and results text. Combined-sex values, 433 adults in Ibb City, Yemen.
The paper's prose gives a percentage interval for absolute lymphocytes;
that interval is deliberately omitted here. This is not a validation set.
"""
import json
import body_model_v25 as body

SOURCE = "https://pmc.ncbi.nlm.nih.gov/articles/PMC11668252/"
# Median and, where unambiguous in the report, 2.5th–97.5th percentile.
REFERENCE = {
    "white_cells": (5.100, 2.810, 8.797),
    "neutrophil_absolute": (2.465, .990, 5.170),
    "lymphocyte_absolute": (2.165, None, None),
    "monocyte_absolute": (.200, .077, .433),
    "eosinophil_absolute": (.160, .046, .384),
    "basophil_absolute": (0.0, 0.0, .070),
}

def audit():
    state, _ = body.evaluate({}, {}, {})
    values = state.values
    return {"source": SOURCE, "scope": "one healthy adult cohort, combined sexes",
            "unit": "10^9/L", "measurements": {
                key: {"model": values[key], "cohort_median": median,
                      "difference_from_median": values[key] - median,
                      "cohort_interval": [low, high] if low is not None else None,
                      "within_cohort_interval": low <= values[key] <= high if low is not None else None}
                for key, (median, low, high) in REFERENCE.items()}}

if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, allow_nan=False))
