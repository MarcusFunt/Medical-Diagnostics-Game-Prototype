"""Compatibility exports for the published whole-body catalogue.

Published case versions import their own catalogue directly. Create a new
versioned catalogue for future cases and keep the v18 snapshot unchanged.
"""
from whole_body_catalogue_v18 import (
    ALL_DIAGNOSES, BY_ID, CONDITIONS, DIAGNOSES, HOUR, MONTH, WEEK, YEAR,
    UNRESOLVED, UNRESOLVED_LABEL, WOMEN_ONLY, Condition,
)
