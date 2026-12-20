"""Phase 1 / step 1: do the spec's product numbers add up to its headline claims?"""

# name, price, cost, weight_kg, revenue_share, refund_rate
PRODUCTS = [
    ("Maceta Terracota L",   34.0, 14.0, 3.4, 0.18, 0.12),
    ("Maceta Terracota S",   16.0,  6.0, 1.1, 0.07, 0.04),
    ("Taza Esmaltada (x2)",  28.0,  7.0, 0.9, 0.14, 0.02),
    ("Bol Desayuno (x2)",    30.0,  8.5, 1.2, 0.11, 0.03),
    ("Plato Llano (x4)",     64.0, 22.0, 4.8, 0.08, 0.09),
    ("Jarron Alto",          48.0, 15.0, 2.2, 0.08, 0.10),
    ("Jarra de Agua",        36.0, 11.0, 1.4, 0.07, 0.04),
    ("Portavelas",           14.0,  3.5, 0.4, 0.08, 0.01),
    ("Bandeja Servir",       42.0, 13.0, 2.0, 0.07, 0.05),
    ("Set Regalo",           39.0, 10.0, 1.3, 0.12, 0.02),
]

assert abs(sum(p[4] for p in PRODUCTS) - 1.0) < 1e-9, "revenue shares must sum to 1"

print(f"{'product':<22}{'sheet margin':>13}")
sheet = 0.0
refund = 0.0
for name, price, cost, kg, share, ref in PRODUCTS:
    m = (price - cost) / price
    sheet += m * share
    refund += ref * share
    print(f"{name:<22}{m:>12.1%}")

print(f"\nrevenue-weighted sheet margin : {sheet:.1%}   (spec says ~54%)")
print(f"revenue-weighted refund rate  : {refund:.1%}   (spec says ~4%)")
