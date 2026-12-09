import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main


class FakeRequest:
    session = {"username": main.APP_USERNAME}

class AnonymousRequest:
    session = {}

class DivisionRequest:
    session = {"username": "division", "role": "division"}


class MemoryMonthlyRange:
    def __init__(
        self,
        sales_rows=None,
        actual_imported_dates=None,
        expected_range=("2025-12-15", "2026-02-10"),
        customer_rows=None,
        forecast_fob_overrides=None,
    ):
        self.expected_range = expected_range
        self.sales_rows = [
            {
                "report_date": "2025-12-15",
                "customer_key": "customer-1",
                "customer_name": "Customer Contoh",
                "operator": "SETU",
                "so": 120,
                "actual": 100,
                "source_file": "daily.xlsx",
                "id": 1,
                "manual_fob": False,
            },
            {
                "report_date": "2026-01-03",
                "customer_key": "customer-1",
                "customer_name": "Customer Contoh",
                "operator": "SETU",
                "so": 80,
                "actual": 75,
                "source_file": "daily.xlsx",
                "id": 2,
                "manual_fob": False,
            },
        ] if sales_rows is None else sales_rows
        self.customer_rows = customer_rows or [{
            "customer_key": "customer-1",
            "customer_name": "Customer Contoh",
            "operator": "SETU",
        }]
        self.forecast_fob_overrides = forecast_fob_overrides or []
        if actual_imported_dates is None:
            actual_imported_dates = ("2025-12-15", "2026-01-03")
        self.actual_imported_dates = set(actual_imported_dates)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, statement, parameters=None):
        if "FROM sales" in statement and "WHERE s.report_date BETWEEN %s AND %s" in statement:
            if parameters != self.expected_range:
                raise AssertionError(f"Unexpected date parameters: {parameters}")
            return SimpleNamespace(fetchall=lambda: self.sales_rows)
        if statement.startswith(
            "SELECT report_date, imported_at FROM daily_actual_imports"
        ):
            return SimpleNamespace(fetchall=lambda: [
                {
                    "report_date": date.fromisoformat(report_date),
                    "imported_at": datetime.combine(
                        date.fromisoformat(report_date) + timedelta(days=1),
                        datetime.min.time(),
                    ),
                }
                for report_date in self.actual_imported_dates
            ])
        if statement.startswith(
            "SELECT customer_key, customer_name, operator, off_from_date, is_fob_customer FROM customers"
        ):
            return SimpleNamespace(fetchall=lambda: self.customer_rows)
        if statement.startswith(
            "SELECT report_date,customer_key,so,actual,is_hidden FROM forecast_fob_overrides"
        ):
            return SimpleNamespace(fetchall=lambda: self.forecast_fob_overrides)
        raise AssertionError(f"Unexpected SQL in monthly range test: {statement}")


class MemoryAveragePriceRange:
    def __init__(
        self,
        region="JAWA BARAT",
        customer_key="customer-1",
        rupiah_multiplier=None,
        price_active=True,
        month="2026-10",
        target_rows=None,
        expected_range=None,
    ):
        self.region = region
        self.customer_key = customer_key
        self.rupiah_multiplier = rupiah_multiplier
        self.price_active = price_active
        self.month = month
        self.target_rows = target_rows or []
        self.expected_range = expected_range
        self.target_query_parameters = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, statement, parameters=None):
        if "FROM monthly_average_price_targets" in statement:
            self.target_query_parameters = parameters
            return SimpleNamespace(fetchall=lambda: self.target_rows)
        if "FROM monthly_average_price_inputs price_inputs" in statement:
            return SimpleNamespace(fetchall=lambda: [])
        if "monthly_average_price_exchange_rates" not in statement:
            raise AssertionError(f"Unexpected SQL in Average Price range test: {statement}")
        expected_dates = self.expected_range or {
            "2026-07": ("2026-07-01", "2026-07-31"),
            "2026-09": ("2026-09-01", "2026-09-30"),
            "2026-10": ("2026-10-01", "2026-10-31"),
        }[self.month]
        if parameters != expected_dates:
            raise AssertionError(f"Unexpected date parameters: {parameters}")
        return SimpleNamespace(fetchall=lambda: [{
            "customer_key": self.customer_key,
            "customer_name": "Customer Contoh",
            "operator": "SETU",
            "period": self.month,
            "so_sm3": 50000,
            "actual_sm3": 28095,
            "region": self.region,
            "price_unit": "USD_MMBTU",
            "price_usd_per_mmbtu": 1,
            "price_rp_per_sm3": 0,
            "rupiah_multiplier": self.rupiah_multiplier,
            "price_active": self.price_active,
            "sm3_override": None,
            "mmbtu_override": None,
            "total_usd_override": None,
            "rupiah_override": None,
            "include_in_summary": True,
            "sm3_per_mmbtu": 29.3078,
            "exchange_rate": 17895,
        }])


class MonthlyRangeTests(unittest.TestCase):
    def test_returns_monthly_customer_totals_for_exact_date_range(self):
        with (
            patch.object(main, "db", return_value=MemoryMonthlyRange()),
            patch.object(main, "get_sales_order_data", return_value={}),
        ):
            result = main.monthly_range_summary(
                FakeRequest(),
                "2025-12-15",
                "2026-02-10",
            )

        self.assertEqual(result["start_date"], "2025-12-15")
        self.assertEqual(result["end_date"], "2026-02-10")
        self.assertEqual(
            [(item["period"], item["so"], item["actual"]) for item in result["items"]],
            [("2025-12", 120, 100), ("2026-01", 80, 75)],
        )

    def test_monthly_range_preserves_fob_customer_marker(self):
        database = MemoryMonthlyRange(
            sales_rows=[{
                "report_date": "2026-01-03",
                "customer_key": "customer-fob",
                "customer_name": "Customer FOB",
                "operator": "SETU",
                "so": 80,
                "actual": 75,
                "source_file": "daily.xlsx",
                "id": 2,
                "manual_fob": False,
                "is_fob_customer": True,
            }],
            expected_range=("2026-01-01", "2026-01-31"),
            customer_rows=[{
                "customer_key": "customer-fob",
                "customer_name": "Customer FOB",
                "operator": "SETU",
                "is_fob_customer": True,
            }],
        )
        with (
            patch.object(main, "db", return_value=database),
            patch.object(main, "get_sales_order_data", return_value={}),
        ):
            result = main.monthly_range_summary(
                FakeRequest(),
                "2026-01-01",
                "2026-01-31",
            )

        self.assertTrue(result["items"][0]["is_fob_customer"])

    def test_monthly_range_lists_effective_off_customer_without_sales(self):
        database = MemoryMonthlyRange(
            sales_rows=[],
            actual_imported_dates=[],
            expected_range=("2026-01-01", "2026-08-31"),
            customer_rows=[{
                "customer_key": "tomimoto",
                "customer_name": "TOMIMOTO",
                "operator": "KHT",
                "off_from_date": date(2026, 7, 1),
            }],
        )
        with (
            patch.object(main, "db", return_value=database),
            patch.object(main, "get_sales_order_data", return_value={}),
        ):
            result = main.monthly_range_summary(
                FakeRequest(),
                "2026-01-01",
                "2026-08-31",
            )

        tomimoto_rows = [
            item for item in result["items"]
            if item["customer_key"] == "tomimoto"
        ]
        self.assertEqual(
            [(item["period"], item["operator"]) for item in tomimoto_rows],
            [
                ("2026-07", "OFF"),
                ("2026-08", "OFF"),
            ],
        )

    def test_forecasts_actual_only_for_dates_without_an_actual_import(self):
        database = MemoryMonthlyRange(
            sales_rows=[
                {
                    "report_date": "2025-12-15",
                    "customer_key": "customer-1",
                    "customer_name": "Customer Contoh",
                    "operator": "SETU",
                    "so": 120,
                    "actual": 100,
                    "source_file": "daily.xlsx",
                    "id": 1,
                    "manual_fob": False,
                },
                {
                    "report_date": "2026-01-03",
                    "customer_key": "customer-1",
                    "customer_name": "Customer Contoh",
                    "operator": "SETU",
                    "so": 80,
                    "actual": 75,
                    "source_file": None,
                    "id": 2,
                    "manual_fob": False,
                },
            ],
            actual_imported_dates=("2025-12-15",),
            expected_range=("2025-12-15", "2026-01-04"),
        )
        sales_orders = {
            "2025-12-15": [{"customer": "Customer Contoh", "so": 900}],
            "2026-01-03": [{"customer": "Customer Contoh", "so": 300}],
            "2026-01-04": [{"customer": "Customer Contoh", "so": 50}],
        }
        with (
            patch.object(main, "db", return_value=database),
            patch.object(main, "get_sales_order_data", return_value=sales_orders),
        ):
            result = main.monthly_range_summary(
                FakeRequest(),
                "2025-12-15",
                "2026-01-04",
            )

        by_month = {item["period"]: item for item in result["items"]}
        self.assertEqual(
            (by_month["2025-12"]["so"], by_month["2025-12"]["actual"]),
            (120, 100),
        )
        self.assertFalse(by_month["2025-12"]["actual_is_forecast"])
        self.assertEqual(
            (by_month["2026-01"]["so"], by_month["2026-01"]["actual"]),
            (350, 350),
        )
        self.assertTrue(by_month["2026-01"]["actual_is_forecast"])

    def test_monthly_range_includes_edited_actuals_for_imported_fob_dates(self):
        report_dates = [f"2026-12-{day:02d}" for day in range(1, 8)]
        customer = {
            "customer_key": "fob-kanaka",
            "customer_name": "KANAKA",
            "operator": "BLORA",
            "is_fob_customer": True,
        }
        database = MemoryMonthlyRange(
            sales_rows=[],
            actual_imported_dates=report_dates,
            expected_range=("2026-12-01", "2026-12-31"),
            customer_rows=[customer],
            forecast_fob_overrides=[
                {
                    "report_date": report_date,
                    "customer_key": "fob-kanaka",
                    "so": 100,
                    "actual": 10,
                    "is_hidden": False,
                }
                for report_date in report_dates
            ],
        )
        sales_orders = {
            report_date: [{"customer": "KANAKA", "so": 100}]
            for report_date in [*report_dates, "2026-12-08"]
        }

        with (
            patch.object(main, "db", return_value=database),
            patch.object(main, "get_sales_order_data", return_value=sales_orders),
        ):
            result = main.monthly_range_summary(
                FakeRequest(),
                "2026-12-01",
                "2026-12-31",
            )

        fob_december = next(
            item for item in result["items"]
            if item["customer_key"] == "fob-kanaka" and item["period"] == "2026-12"
        )
        self.assertEqual(fob_december["actual"], 170)

    def test_rejects_reversed_date_range(self):
        with self.assertRaises(main.HTTPException) as raised:
            main.monthly_range_summary(
                FakeRequest(),
                "2026-02-10",
                "2025-12-15",
            )

        self.assertEqual(raised.exception.status_code, 400)

    def test_calculates_average_price_totals_for_the_selected_date_range(self):
        with patch.object(main, "db", return_value=MemoryAveragePriceRange()):
            result = main.monthly_average_price_range(
                FakeRequest(),
                "2026-10-01",
                "2026-10-31",
            )

        row = result["rows"][0]
        expected_sm3 = 28095
        expected_mmbtu = expected_sm3 / 29.3078
        self.assertEqual(row["sm3"], expected_sm3)
        self.assertTrue(row["has_valid_price"])
        self.assertAlmostEqual(row["volume_mmbtu"], expected_mmbtu)
        self.assertAlmostEqual(row["total_usd"], expected_mmbtu)
        self.assertAlmostEqual(row["rupiah"], expected_mmbtu * 17895)
        self.assertAlmostEqual(result["totals"]["mmbtu"], expected_mmbtu)
        self.assertAlmostEqual(
            result["totals"]["average_price_rp_sm3"],
            row["rupiah"] / expected_sm3,
        )

    def test_returns_targets_for_the_month_at_the_end_of_the_range(self):
        target_rows = [
            {"region": "JAWA BARAT", "target_price_rp_sm3": 8250},
            {"region": "JAWA TENGAH", "target_price_rp_sm3": 9430},
            {"region": "JAWA TIMUR", "target_price_rp_sm3": 7000},
        ]
        database = MemoryAveragePriceRange(
            target_rows=target_rows,
            expected_range=("2026-10-15", "2026-11-30"),
        )
        with patch.object(
            main,
            "db",
            return_value=database,
        ):
            result = main.monthly_average_price_range(
                FakeRequest(),
                "2026-10-15",
                "2026-11-30",
            )

        self.assertEqual(result["target_month"], "2026-11")
        self.assertEqual(database.target_query_parameters, ("2026-11-01",))
        self.assertEqual(result["targets"], {
            "JAWA BARAT": 8250,
            "JAWA TENGAH": 9430,
            "JAWA TIMUR": 7000,
        })

    def test_applies_rupiah_multiplier_to_winglok_in_date_range(self):
        with patch.object(
            main,
            "db",
            return_value=MemoryAveragePriceRange(
                customer_key="winglokksoebm",
                rupiah_multiplier=8225,
            ),
        ):
            result = main.monthly_average_price_range(
                FakeRequest(),
                "2026-10-01",
                "2026-10-31",
            )

        row = result["rows"][0]
        self.assertAlmostEqual(row["rupiah"], row["total_usd"] * 8225)
        self.assertAlmostEqual(result["totals"]["rupiah"], row["rupiah"])

    def test_september_bi_surcharge_off_from_sheet_suppresses_range_calculations(self):
        with patch.object(
            main,
            "db",
            return_value=MemoryAveragePriceRange(
                customer_key="bisurcharge",
                price_active=False,
                month="2026-09",
            ),
        ):
            result = main.monthly_average_price_range(
                FakeRequest(),
                "2026-09-01",
                "2026-09-30",
            )

        row = result["rows"][0]
        self.assertEqual(row["actual_sm3"], 28095)
        self.assertEqual(row["sm3"], 0)
        self.assertEqual(row["volume_mmbtu"], 0)
        self.assertEqual(row["total_usd"], 0)
        self.assertEqual(row["rupiah"], 0)
        self.assertFalse(row["price_active"])
        self.assertFalse(row["has_valid_price"])

    def test_ignores_old_rupiah_multiplier_for_kgm_in_date_range(self):
        with patch.object(
            main,
            "db",
            return_value=MemoryAveragePriceRange(
                customer_key="kgmksorrs",
                rupiah_multiplier=9450,
            ),
        ):
            result = main.monthly_average_price_range(
                FakeRequest(),
                "2026-10-01",
                "2026-10-31",
            )

        row = result["rows"][0]
        self.assertIsNone(row["rupiah_multiplier"])
        self.assertAlmostEqual(row["rupiah"], row["total_usd"] * 17895)

    def test_excludes_pentawira_from_average_price_date_range(self):
        with patch.object(
            main,
            "db",
            return_value=MemoryAveragePriceRange(customer_key="pentawiraksoren"),
        ):
            result = main.monthly_average_price_range(
                FakeRequest(),
                "2026-10-01",
                "2026-10-31",
            )

        self.assertEqual(result["rows"], [])
        self.assertEqual(result["totals"]["sm3"], 0)

    def test_excludes_east_java_from_consolidated_range_totals_from_september(self):
        with patch.object(
            main,
            "db",
            return_value=MemoryAveragePriceRange(region="JAWA TIMUR"),
        ):
            result = main.monthly_average_price_range(
                FakeRequest(),
                "2026-10-01",
                "2026-10-31",
            )

        self.assertFalse(result["rows"][0]["include_in_summary"])
        self.assertEqual(result["totals"]["sm3"], 0)
        self.assertEqual(result["totals"]["rupiah"], 0)

    def test_public_can_view_aggregate_average_price_without_customer_details(self):
        with patch.object(main, "db", return_value=MemoryAveragePriceRange()):
            result = main.monthly_average_price_range(
                AnonymousRequest(),
                "2026-10-01",
                "2026-10-31",
            )

        self.assertEqual(result["rows"], [])
        self.assertEqual(result["valid_price_count"], 1)
        expected_average = result["totals"]["rupiah"] / result["totals"]["sm3"]
        self.assertAlmostEqual(
            result["regions"][0]["average_price_rp_sm3"],
            expected_average,
        )
        self.assertAlmostEqual(
            result["totals"]["average_price_rp_sm3"],
            expected_average,
        )

    def test_legacy_division_session_only_receives_public_aggregate(self):
        with patch.object(main, "db", return_value=MemoryAveragePriceRange()):
            result = main.monthly_average_price_range(
                DivisionRequest(),
                "2026-10-01",
                "2026-10-31",
            )
        self.assertEqual(result["rows"], [])
        self.assertEqual(result["valid_price_count"], 1)

    def test_user_can_view_average_price_customer_details(self):
        user_request = SimpleNamespace(session={"username": "reader", "role": "user"})
        with (
            patch.object(main, "require_home_access"),
            patch.object(main, "db", return_value=MemoryAveragePriceRange()),
        ):
            result = main.monthly_average_price_range(
                user_request,
                "2026-10-01",
                "2026-10-31",
            )
        self.assertEqual(result["rows"][0]["customer"], "Customer Contoh")
        self.assertEqual(result["rows"][0]["sm3"], 28095)

    def test_excludes_customers_without_valid_price_from_average_totals(self):
        class IncludesUnpricedCustomer(MemoryAveragePriceRange):
            def execute(self, statement, parameters=None):
                result = super().execute(statement, parameters)
                if (
                    "FROM monthly_average_price_inputs price_inputs" in statement
                    or "FROM monthly_average_price_targets" in statement
                ):
                    return result
                rows = result.fetchall()
                rows.append({
                    **rows[0],
                    "customer_key": "customer-2",
                    "customer_name": "Belum Ada Harga",
                    "actual_sm3": 100000,
                    "so_sm3": 50000,
                    "price_usd_per_mmbtu": 0,
                })
                return SimpleNamespace(fetchall=lambda: rows)

        with patch.object(main, "db", return_value=IncludesUnpricedCustomer()):
            result = main.monthly_average_price_range(
                FakeRequest(),
                "2026-10-01",
                "2026-10-31",
            )

        valid_row, unpriced_row = result["rows"]
        self.assertTrue(valid_row["has_valid_price"])
        self.assertFalse(unpriced_row["has_valid_price"])
        self.assertEqual(result["totals"]["sm3"], valid_row["sm3"])
        self.assertEqual(result["totals"]["rupiah"], valid_row["rupiah"])

    def test_keeps_summary_excluded_customer_visible_but_out_of_range_totals(self):
        class ExcludesSummaryCustomer(MemoryAveragePriceRange):
            def execute(self, statement, parameters=None):
                result = super().execute(statement, parameters)
                if (
                    "FROM monthly_average_price_inputs price_inputs" in statement
                    or "FROM monthly_average_price_targets" in statement
                ):
                    return result
                rows = result.fetchall()
                rows[0]["include_in_summary"] = False
                return SimpleNamespace(fetchall=lambda: rows)

        with patch.object(main, "db", return_value=ExcludesSummaryCustomer()):
            result = main.monthly_average_price_range(
                FakeRequest(),
                "2026-10-01",
                "2026-10-31",
            )

        self.assertEqual(len(result["rows"]), 1)
        self.assertFalse(result["rows"][0]["include_in_summary"])
        self.assertEqual(result["totals"]["sm3"], 0)
        self.assertEqual(result["totals"]["rupiah"], 0)

    def test_uses_imported_actual_volume_instead_of_workbook_overrides(self):
        class WorkbookAveragePriceRange(MemoryAveragePriceRange):
            def execute(self, statement, parameters=None):
                result = super().execute(statement, parameters)
                rows = result.fetchall()
                if rows:
                    rows[0].update({
                        "sm3_override": 1200,
                        "mmbtu_override": 42,
                        "total_usd_override": 500,
                        "rupiah_override": 8400000,
                    })
                return SimpleNamespace(fetchall=lambda: rows)

        with patch.object(main, "db", return_value=WorkbookAveragePriceRange()):
            result = main.monthly_average_price_range(
                FakeRequest(),
                "2026-10-01",
                "2026-10-31",
            )

        row = result["rows"][0]
        expected_mmbtu = 28095 / 29.3078
        self.assertEqual(row["sm3"], 28095)
        self.assertAlmostEqual(row["volume_mmbtu"], expected_mmbtu)
        self.assertAlmostEqual(row["total_usd"], expected_mmbtu)
        self.assertAlmostEqual(row["rupiah"], expected_mmbtu * 17895)
        self.assertIsNone(row["sm3_override"])
        self.assertEqual(result["totals"]["sm3"], 28095)
        self.assertAlmostEqual(result["totals"]["rupiah"], expected_mmbtu * 17895)

    def test_ignores_legacy_workbook_summary_for_complete_month(self):
        class WorkbookSummaryAveragePriceRange(MemoryAveragePriceRange):
            def execute(self, statement, parameters=None):
                result = super().execute(statement, parameters)
                if "FROM monthly_average_price_inputs price_inputs" not in statement:
                    return result
                return SimpleNamespace(fetchall=lambda: [{
                    "customer_key": "customer-1",
                    "customer_name": "Customer Contoh",
                    "operator": "SETU",
                    "period": "2026-10",
                    "region": "JAWA BARAT",
                    "price_unit": "USD_MMBTU",
                    "price_usd_per_mmbtu": 1,
                    "price_rp_per_sm3": 0,
                    "sm3_override": 1200,
                    "mmbtu_override": 42,
                    "total_usd_override": 500,
                    "rupiah_override": 8400000,
                    "include_in_summary": True,
                    "sm3_per_mmbtu": 29.3078,
                    "exchange_rate": 17895,
                    "workbook_summary_sm3": 1000,
                    "workbook_summary_rupiah": 9000000,
                }])

        with patch.object(main, "db", return_value=WorkbookSummaryAveragePriceRange()):
            result = main.monthly_average_price_range(
                FakeRequest(),
                "2026-10-01",
                "2026-10-31",
            )

        self.assertEqual(result["totals"]["sm3"], result["rows"][0]["sm3"])
        self.assertNotEqual(result["totals"]["sm3"], 1000)
        self.assertEqual(result["totals"]["rupiah"], result["rows"][0]["rupiah"])
        self.assertNotEqual(result["totals"]["rupiah"], 9000000)

    def test_calculates_totals_from_imported_actual_when_workbook_mmbtu_override_exists(self):
        class WorkbookMmbtuOnlyRange(MemoryAveragePriceRange):
            def execute(self, statement, parameters=None):
                result = super().execute(statement, parameters)
                rows = result.fetchall()
                if rows:
                    rows[0]["mmbtu_override"] = 42
                return SimpleNamespace(fetchall=lambda: rows)

        with patch.object(main, "db", return_value=WorkbookMmbtuOnlyRange()):
            result = main.monthly_average_price_range(
                FakeRequest(),
                "2026-10-01",
                "2026-10-31",
            )

        row = result["rows"][0]
        expected_mmbtu = 28095 / 29.3078
        self.assertAlmostEqual(row["volume_mmbtu"], expected_mmbtu)
        self.assertAlmostEqual(row["total_usd"], expected_mmbtu)
        self.assertAlmostEqual(row["rupiah"], expected_mmbtu * 17895)
        self.assertIsNone(row["mmbtu_override"])
        self.assertAlmostEqual(result["totals"]["usd"], expected_mmbtu)
        self.assertAlmostEqual(result["totals"]["rupiah"], expected_mmbtu * 17895)

    def test_does_not_use_workbook_overrides_without_required_conversions(self):
        class WorkbookTotalsWithoutConversions(MemoryAveragePriceRange):
            def execute(self, statement, parameters=None):
                if (
                    "FROM monthly_average_price_inputs price_inputs" in statement
                    or "FROM monthly_average_price_targets" in statement
                ):
                    return SimpleNamespace(fetchall=lambda: [])
                result = super().execute(statement, parameters)
                row = result.fetchall()[0]
                row.update({
                    "operator": "OFF",
                    "sm3_per_mmbtu": 0,
                    "exchange_rate": 0,
                    "sm3_override": 1200,
                    "mmbtu_override": 42,
                    "total_usd_override": 500,
                    "rupiah_override": 8400000,
                })
                return SimpleNamespace(fetchall=lambda: [row])

        with patch.object(main, "db", return_value=WorkbookTotalsWithoutConversions()):
            result = main.monthly_average_price_range(
                FakeRequest(),
                "2026-10-01",
                "2026-10-31",
            )

        self.assertFalse(result["rows"][0]["has_valid_price"])
        self.assertEqual(result["rows"][0]["sm3"], 28095)
        self.assertIsNone(result["rows"][0]["mmbtu_override"])
        self.assertEqual(result["totals"]["sm3"], 0)
        self.assertEqual(result["totals"]["mmbtu"], 0)
        self.assertEqual(result["totals"]["usd"], 0)
        self.assertEqual(result["totals"]["rupiah"], 0)

    def test_ignores_full_month_overrides_for_a_partial_date_range(self):
        class PartialWorkbookAveragePriceRange(MemoryAveragePriceRange):
            def execute(self, statement, parameters=None):
                if "FROM monthly_average_price_targets" in statement:
                    return SimpleNamespace(fetchall=lambda: [])
                if "FROM monthly_average_price_inputs price_inputs" in statement:
                    return SimpleNamespace(fetchall=lambda: [])
                return SimpleNamespace(fetchall=lambda: [{
                    "customer_key": "customer-1",
                    "customer_name": "Customer Contoh",
                    "operator": "SETU",
                    "period": "2026-10",
                    "so_sm3": 50000,
                    "actual_sm3": 28095,
                    "region": "JAWA BARAT",
                    "price_unit": "USD_MMBTU",
                    "price_usd_per_mmbtu": 1,
                    "price_rp_per_sm3": 0,
                    "sm3_override": 1200,
                    "mmbtu_override": 42,
                    "total_usd_override": 500,
                    "rupiah_override": 8400000,
                    "sm3_per_mmbtu": 29.3078,
                    "exchange_rate": 17895,
                }])

        with patch.object(main, "db", return_value=PartialWorkbookAveragePriceRange()):
            result = main.monthly_average_price_range(
                FakeRequest(),
                "2026-10-15",
                "2026-10-31",
            )

        self.assertEqual(result["totals"]["sm3"], 28095)
        self.assertAlmostEqual(
            result["totals"]["rupiah"],
            28095 / 29.3078 * 17895,
        )

    def test_calculates_rupiah_priced_rows_in_selected_range(self):
        class RupiahAveragePriceRange(MemoryAveragePriceRange):
            def execute(self, statement, parameters=None):
                result = super().execute(statement, parameters)
                if (
                    "FROM monthly_average_price_inputs price_inputs" in statement
                    or "FROM monthly_average_price_targets" in statement
                ):
                    return result
                rows = result.fetchall()
                rows[0]["price_unit"] = "IDR_SM3"
                rows[0]["price_usd_per_mmbtu"] = 0
                rows[0]["price_rp_per_sm3"] = 8725
                return SimpleNamespace(fetchall=lambda: rows)

        with patch.object(main, "db", return_value=RupiahAveragePriceRange()):
            result = main.monthly_average_price_range(
                FakeRequest(),
                "2026-10-01",
                "2026-10-31",
            )

        row = result["rows"][0]
        self.assertEqual(row["price_unit"], "IDR_SM3")
        self.assertAlmostEqual(row["rupiah"], row["sm3"] * 8725)
        self.assertAlmostEqual(row["total_usd"], row["rupiah"] / 17895)


if __name__ == "__main__":
    unittest.main()
