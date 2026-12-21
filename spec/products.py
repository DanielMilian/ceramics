"""Single source of truth for Argila Studio (FICTIONAL data)."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    price: float       # EUR, incl. no VAT handling yet
    cost: float        # EUR, what the Google Sheet says
    weight_kg: float
    rev_share: float   # share of revenue
    refund_rate: float # share of units refunded


PRODUCTS = [
    Product("PLT-L", "Maceta Terracota L",  34.0, 14.0, 3.4, 0.18, 0.12),
    Product("PLT-S", "Maceta Terracota S",  16.0,  6.0, 1.1, 0.07, 0.04),
    Product("MUG-2", "Taza Esmaltada (x2)", 28.0,  7.0, 0.9, 0.14, 0.02),
    Product("BWL-2", "Bol Desayuno (x2)",   30.0,  8.5, 1.2, 0.11, 0.03),
    Product("PLA-4", "Plato Llano (x4)",    64.0, 22.0, 4.8, 0.08, 0.09),
    Product("VAS-H", "Jarron Alto",         48.0, 15.0, 2.2, 0.08, 0.10),
    Product("JUG-W", "Jarra de Agua",       36.0, 11.0, 1.4, 0.07, 0.04),
    Product("CND-1", "Portavelas",          14.0,  3.5, 0.4, 0.08, 0.01),
    Product("TRY-S", "Bandeja Servir",      42.0, 13.0, 2.0, 0.07, 0.05),
    Product("GFT-1", "Set Regalo",          39.0, 10.0, 1.3, 0.12, 0.02),
]

# (target, tolerance) -- decision B: keep costs, headlines follow the data
TARGETS = {
    "sheet_margin": (0.69, 0.01),
    "refund_rate": (0.055, 0.005),
}


# --- advertising ---
AD_PCT_OF_REVENUE = 0.169                      # monthly ad budget = 16.9% of merchandise revenue
CHANNEL_SHARE = {"meta": 0.65, "google": 0.35}
AD_SHARE = {                                   # share of the ad budget per SKU (sums to 1)
    "PLT-L": 0.29, "PLT-S": 0.07, "MUG-2": 0.08, "BWL-2": 0.09, "PLA-4": 0.08,
    "VAS-H": 0.09, "JUG-W": 0.08, "CND-1": 0.05, "TRY-S": 0.08, "GFT-1": 0.09,
}
