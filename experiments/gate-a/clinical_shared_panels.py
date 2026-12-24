"""Pinned shared CBC and ferritin measurement definitions; display units unchanged."""
CBC = (
    ("haemoglobin", "Haemoglobin", "g/L", None),
    ("mcv", "MCV", "fL", "80–100"),
    ("white_cells", "White cell count", "×10⁹/L", "4–11"),
    ("red_cells", "Red cell count", "10¹²/L", {"female": "3.8–5.2", "male": "4.3–5.7"}),
    ("haematocrit", "Haematocrit", "%", {"female": "36–46", "male": "40–50"}),
    ("mch", "MCH", "pg", "27–33"),
    ("mchc", "MCHC", "g/L", "320–360"),
    ("platelets", "Platelet count", "×10⁹/L", "150–400"),
)
FERRITIN = (("ferritin", "Ferritin", "µg/L", "15–150"),)
