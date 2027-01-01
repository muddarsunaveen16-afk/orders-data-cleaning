"""Clean a messy orders CSV, report the problems and total delivered revenue."""
import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
COLUMNS = ["order_id", "order_date", "customer_id", "city", "product",
           "quantity", "unit_price_inr", "status"]
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d %b %Y")  # slash dates are day-first
STATUSES = {"delivered": "Delivered", "shipped": "Shipped",
            "returned": "Returned", "cancelled": "Cancelled",
            "canceled": "Cancelled"}


def load_orders(path) -> pd.DataFrame:
    """Load every value as text, so nothing is changed before inspection."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False,
                     encoding="utf-8-sig")
    missing = set(COLUMNS) - set(clean_column_names(df).columns)
    if missing:
        raise ValueError(f"Missing columns: {', '.join(sorted(missing))}")
    return df


def clean_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with lower_snake_case column names."""
    return df.rename(columns=lambda c: re.sub(r"\W+", "_", c.strip().lower()))


def inspect_dataset(df: pd.DataFrame) -> str:
    """Describe the raw data."""
    blanks = df.apply(lambda s: s.str.strip().eq("")).sum()
    parts = [
        f"Rows: {len(df)}   Columns: {df.shape[1]}",
        f"Column names: {', '.join(df.columns)}",
        f"\nFirst five rows:\n{df.head().to_string(index=False)}",
        f"\nLast five rows:\n{df.tail().to_string(index=False)}",
        f"\nData types:\n{df.dtypes.to_string()}",
        f"\nMissing values:\n{blanks.to_string()}",
        f"\nExact duplicate rows: {df.duplicated().sum()}",
        f"City values: {sorted(df['city'].unique())}",
        f"Status values: {sorted(df['status'].unique())}",
    ]
    return "\n".join(parts)


def _date_format(value: str) -> str:
    for fmt in DATE_FORMATS:
        try:
            datetime.strptime(value.strip(), fmt)
            return fmt
        except ValueError:
            pass
    return "unrecognised"


def identify_data_issues(df: pd.DataFrame) -> dict:
    """Count the affected raw rows for each kind of problem (0 = not found)."""
    formats = df["order_date"].map(_date_format)
    quantity = clean_quantities(df)["quantity"]
    price = clean_prices(df)["unit_price_inr"]
    blank_qty = df["quantity"].str.strip().eq("")
    return {
        "Exact duplicate rows": int(df.duplicated().sum()),
        "Dates not in YYYY-MM-DD": int(formats.isin(DATE_FORMATS[1:]).sum()),
        "Unrecognised or missing dates": int(formats.eq("unrecognised").sum()),
        "City spacing or capitalisation": int(
            (clean_city_names(df)["city"] != df["city"]).sum()),
        "Prices with symbols or commas": int(
            df["unit_price_inr"].str.contains(r"[^\d.]").sum()),
        "Missing or invalid prices": int(price.isna().sum()),
        "Missing quantities": int(blank_qty.sum()),
        "Invalid quantities": int((quantity.isna() & ~blank_qty).sum()),
        "Inconsistent status values": int(
            (clean_status(df)["status"] != df["status"]).sum()),
        "Unknown status values": int(
            (~df["status"].str.strip().str.lower().isin(STATUSES)).sum()),
        "Extra spaces in other text": int(
            (clean_text_columns(df) != df).any(axis=1).sum()),
    }


def clean_dates(df):
    """Convert known formats to YYYY-MM-DD; leave others missing."""
    def convert(value):
        fmt = _date_format(value)
        if fmt == "unrecognised":
            return np.nan
        return datetime.strptime(value.strip(), fmt).strftime("%Y-%m-%d")
    return df.assign(order_date=df["order_date"].map(convert))


def clean_city_names(df):
    """Trim spaces and use Title Case."""
    return df.assign(city=df["city"].str.split().str.join(" ").str.title())


def clean_prices(df):
    """Remove rupee signs and commas; non-positive values become missing."""
    text = df["unit_price_inr"].astype(str).str.replace(r"[₹,\s]", "", regex=True)
    number = pd.to_numeric(text, errors="coerce")
    return df.assign(unit_price_inr=number.where(
        (number > 0) & np.isfinite(number)))


def clean_quantities(df):
    """Keep positive whole numbers. Missing quantities are never guessed."""
    number = pd.to_numeric(df["quantity"].astype(str).str.strip(),
                           errors="coerce")
    valid = (number > 0) & (number % 1 == 0)
    return df.assign(quantity=number.where(valid).astype("Int64"))


def clean_status(df):
    """Standardise known statuses; unknown ones are only trimmed."""
    text = df["status"].str.strip()
    return df.assign(status=text.str.lower().map(STATUSES).fillna(text))


def clean_text_columns(df):
    """Trim extra spaces in ID and product columns."""
    columns = ["order_id", "customer_id", "product"]
    return df.assign(**{c: df[c].str.split().str.join(" ") for c in columns})


def remove_exact_duplicates(df):
    """Drop rows that repeat an earlier row in every column."""
    return df.drop_duplicates().reset_index(drop=True)


def validate_cleaned_data(df) -> list:
    """List the problems that need a person to check them."""
    notes = []
    for column in COLUMNS:
        empty = df[column].isna() | df[column].astype(str).str.strip().eq("")
        if empty.any():
            ids = ", ".join(df.loc[empty, "order_id"])
            notes.append(f"{empty.sum()} missing {column}: {ids}")
    repeated = df.loc[df["order_id"].duplicated(), "order_id"]
    if len(repeated):
        notes.append(f"Conflicting order IDs: {', '.join(repeated.unique())}")
    unknown = ~df["status"].isin(STATUSES.values())
    if unknown.any():
        notes.append(f"Unknown status: {', '.join(df.loc[unknown, 'order_id'])}")
    prices = df.groupby("product")["unit_price_inr"].nunique()
    for product in prices[prices > 1].index:
        notes.append(f"More than one price for {product}")
    return notes


def save_cleaned_data(df, path):
    df.to_csv(path, index=False, encoding="utf-8")


def calculate_revenue_by_city(df) -> pd.DataFrame:
    """Revenue for delivered orders; rows without quantity or price are left out."""
    delivered = df[df["status"] == "Delivered"]
    usable = delivered.dropna(subset=["quantity", "unit_price_inr"])
    revenue = usable["quantity"].astype(float) * usable["unit_price_inr"]
    result = (usable.assign(revenue_inr=revenue)
              .groupby("city", as_index=False)
              .agg(orders=("order_id", "count"),
                   revenue_inr=("revenue_inr", "sum")))
    return result.sort_values("revenue_inr", ascending=False, ignore_index=True)


def generate_cleaning_report(raw, clean, issues, notes, revenue) -> str:
    found = [f"- {k}: {v}" for k, v in issues.items() if v]
    absent = [f"- {k}" for k, v in issues.items() if not v]
    manual = ("Missing quantities", "Missing or invalid prices",
              "Invalid quantities", "Unrecognised or missing dates",
              "Unknown status values")
    fixed = [f"- {k}" for k, v in issues.items() if v and k not in manual]
    delivered = clean[clean["status"] == "Delivered"]
    skipped = delivered[delivered[["quantity", "unit_price_inr"]]
                        .isna().any(axis=1)]
    return "\n".join([
        "# Data Cleaning Report", "",
        f"Rows before: {len(raw)}  ", f"Rows after: {len(clean)}", "",
        "## Issues detected (affected raw rows)", *found, "",
        "## Issues not detected", *absent, "",
        "## Corrected", *fixed, "",
        "## Needs manual attention", *([f"- {n}" for n in notes] or ["- None"]),
        "", "## Delivered revenue by city", "```",
        revenue.to_string(index=False), "```",
        f"Total: INR {revenue['revenue_inr'].sum():,.0f}  ",
        f"Delivered orders left out (missing data): {len(skipped)}", "",
        "Assumption: dates written as 04/10/2026 are day/month/year.", ""])


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Clean an orders CSV file.")
    parser.add_argument("input", nargs="?",
                        default=BASE / "data" / "messy-orders-sample.csv")
    parser.add_argument("--output-dir", default=BASE / "output", type=Path)
    args = parser.parse_args(argv)
    try:
        raw = clean_column_names(load_orders(args.input))
        print(inspect_dataset(raw))
        issues = identify_data_issues(raw)
        print("\nISSUE SUMMARY")
        for name, count in issues.items():
            print(f"  {name}: {count or 'not detected'}")
        df = remove_exact_duplicates(raw)
        for step in (clean_text_columns, clean_dates, clean_city_names,
                     clean_prices, clean_quantities, clean_status):
            df = step(df)
        notes = validate_cleaned_data(df)
        revenue = calculate_revenue_by_city(df)
        report = generate_cleaning_report(raw, df, issues, notes, revenue)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        save_cleaned_data(df, args.output_dir / "orders_clean.csv")
        revenue.to_csv(args.output_dir / "revenue_by_city.csv", index=False)
        (args.output_dir / "cleaning_report.md").write_text(
            report, encoding="utf-8")
    except (OSError, ValueError) as error:
        print(f"ERROR: {error}")
        return 1
    print("\n" + report)
    print(f"Files saved in {args.output_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
