import tempfile
import unittest
from pathlib import Path

import pandas as pd

import clean_orders as co


def frame(**changes):
    row = dict(zip(co.COLUMNS, ["O1", "04/10/2026", "C1", " PUNE ", "Lamp",
                                "2", "₹1,299", "DELIVERED"]))
    row.update(changes)
    return pd.DataFrame([row])


class CleaningTests(unittest.TestCase):
    def test_dates(self):
        for value in ("2026-10-04", "04/10/2026", "4 Oct 2026"):
            result = co.clean_dates(frame(order_date=value))
            self.assertEqual(result.order_date[0], "2026-10-04")
        self.assertTrue(pd.isna(
            co.clean_dates(frame(order_date="31/02/2026")).order_date[0]))

    def test_city_price_status(self):
        self.assertEqual(co.clean_city_names(frame()).city[0], "Pune")
        self.assertEqual(co.clean_prices(frame()).unit_price_inr[0], 1299)
        self.assertEqual(co.clean_status(frame(status="canceled")).status[0],
                         "Cancelled")

    def test_bad_quantities_are_not_guessed(self):
        for value in ("", "0", "-1", "1.5", "two"):
            self.assertTrue(pd.isna(
                co.clean_quantities(frame(quantity=value)).quantity[0]))

    def test_duplicates(self):
        data = pd.concat([frame(), frame()])
        self.assertEqual(len(co.remove_exact_duplicates(data)), 1)

    def test_revenue_counts_only_complete_delivered_orders(self):
        data = pd.concat([frame(), frame(status="Shipped"),
                          frame(quantity="")], ignore_index=True)
        for step in (co.clean_city_names, co.clean_prices,
                     co.clean_quantities, co.clean_status):
            data = step(data)
        self.assertEqual(co.calculate_revenue_by_city(data).revenue_inr.sum(),
                         2598)

    def test_full_run_on_sample(self):
        with tempfile.TemporaryDirectory() as folder:
            source = co.BASE / "data" / "messy-orders-sample.csv"
            self.assertEqual(co.main([str(source), "--output-dir", folder]), 0)
            result = pd.read_csv(Path(folder) / "orders_clean.csv")
        self.assertEqual(len(result), 120)
        self.assertTrue(result.order_id.is_unique)
        self.assertEqual(result.city.nunique(), 6)


if __name__ == "__main__":
    unittest.main()
