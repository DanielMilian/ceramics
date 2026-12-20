"""Phase 1: do the product numbers add up to the headline claims?"""
from products import PRODUCTS, TARGETS

share_sum = sum(p.rev_share for p in PRODUCTS)
sheet = sum((p.price - p.cost) / p.price * p.rev_share for p in PRODUCTS)
refund = sum(p.refund_rate * p.rev_share for p in PRODUCTS)

checks = [
    ("revenue shares sum to 100%", share_sum, (1.0, 1e-9)),
    ("sheet margin", sheet, TARGETS["sheet_margin"]),
    ("refund rate", refund, TARGETS["refund_rate"]),
]

ok_all = True
for label, value, (target, tol) in checks:
    ok = abs(value - target) <= tol
    ok_all &= ok
    print(f"{label:<28}{value:>7.1%}  target {target:.1%} ±{tol:.1%}  {'OK' if ok else 'FAIL'}")

raise SystemExit(0 if ok_all else 1)
