# Data Cleaning Script: Messy Orders Dataset

EdVyro Python Development Internship, Milestone 3 of 5.

## What it does
Inspects the raw CSV, lists data-quality problems, removes exact duplicates,
standardises dates, cities, prices and statuses, and reports revenue by city
for delivered orders.

## Run
Requires Python 3.10+.
```bash
pip install -r requirements.txt
python clean_orders.py
python -m unittest -v
```
Another file: `python clean_orders.py path/to/orders.csv`

## Output (`output/`)
- `orders_clean.csv`
- `cleaning_report.md`
- `revenue_by_city.csv`

## Cleaning decisions
- Slash dates are read as day/month/year.
- Missing quantities stay blank and are listed for manual checking, not guessed.
- Revenue is quantity × unit price, only for Delivered orders with both values.
- "canceled" and "Cancelled" become "Cancelled".
