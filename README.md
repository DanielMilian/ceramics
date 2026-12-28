# Argila Studio: your numbers in one place

**[Open the live dashboard](https://argila-studio.streamlit.app/)**

![Argila Studio dashboard with fictional data](docs/argila_dashboard.png)

> **All data in this project is FICTIONAL.** Argila Studio is an invented ceramics shop.

Marta sells handmade ceramics in Gràcia, Barcelona. Her margin looks high, but she is always short of cash. This project joins her five data sources to show where the money goes.

**What it finds**
- The spreadsheet says ~69% margin. The true margin is ~30%.
- The best-selling product, a large planter, loses money on every sale.
- Customers who start with a mug or gift set come back far more often (~33% vs ~9%).

**Sources:** Shopify, Stripe, a product-cost sheet, Meta and Google Ads, carrier invoices.

**Pipeline:** Python generator → DuckDB → dbt (with tests) → Parquet → Streamlit 

## Machine learning: who to email, and when
- **When:** second orders typically arrive about 68 days after the first (Kaplan-Meier, `scripts/reorder_timing.py`), so the reminder window is day 46 to 104.
- **Who:** a logistic regression was tested on newer customers against a one-line rule (repeat rate by first basket). AUC 0.670 vs 0.676, so the rule is used (`scripts/propensity.py`).
- **Output:** a precomputed list in `data/marts/`, built by `make all`. No paid API calls.

The data is synthetic, so the model can only find patterns the generator created. The effect of a reminder email is not measured.

## Run it

Requires Python 3.12 and `make`.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
make all
```

The build ends with 5 expected warnings: data problems planted on purpose.

## Layout

| Folder | Content |
|---|---|
| `spec/` | Product definitions and story checks |
| `scripts/` | Data generator, loader, Parquet export |
| `dbt/` | Staging, intermediate and mart models |
| `data/marts/` | Committed tables that the dashboard reads |
| `dashboard/` | Streamlit app |

## Limits
The effect of ad spend is an assumption, not measured: the fictional ads do not drive orders.
