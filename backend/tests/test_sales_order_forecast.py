import json
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main


class SalesOrderForecastTests(unittest.TestCase):
    def test_removed_forecast_customer_is_hidden_when_it_has_no_actual(self):
        future_date = main._business_today() + timedelta(days=14)
        report_date = future_date.isoformat()
        customer = {
            "customer_key": "customer-fob",
            "customer_name": "Customer FOB",
            "operator": "SETU",
            "is_fob_customer": True,
        }

        rows, _ = main.overlay_sales_order_forecast(
            [{
                "report_date": report_date,
                "customer_key": "customer-fob",
                "customer_name": "Customer FOB",
                "operator": "SETU",
                "so": 300,
                "actual": 250,
                "source_file": "stale-import.xlsx",
                "manual_fob": False,
            }],
            [customer],
            {},
            future_date,
            future_date,
            forecast_only_unimported_dates=True,
        )

        self.assertEqual(rows, [])

    def test_zero_forecast_customer_stays_visible_when_present_in_sheet(self):
        future_date = main._business_today() + timedelta(days=14)
        report_date = future_date.isoformat()
        customer = {
            "customer_key": "customer-fob",
            "customer_name": "Customer FOB",
            "operator": "SETU",
            "is_fob_customer": True,
        }

        rows, _ = main.overlay_sales_order_forecast(
            [{
                "report_date": report_date,
                "customer_key": "customer-fob",
                "customer_name": "Customer FOB",
                "operator": "SETU",
                "so": 300,
                "actual": 250,
                "source_file": "stale-import.xlsx",
                "manual_fob": False,
            }],
            [customer],
            {report_date: [{"customer": "Customer FOB", "so": 0}]},
            future_date,
            future_date,
            forecast_only_unimported_dates=True,
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["so"], 0)
        self.assertTrue(rows[0]["is_fob_customer"])

    def test_confirmed_actual_stays_visible_when_customer_leaves_forecast_sheet(self):
        report_date = main._business_today().isoformat()
        customer = {
            "customer_key": "customer-fob",
            "customer_name": "Customer FOB",
            "operator": "SETU",
            "is_fob_customer": True,
        }

        rows, _ = main.overlay_sales_order_forecast(
            [{
                "report_date": report_date,
                "customer_key": "customer-fob",
                "customer_name": "Customer FOB",
                "operator": "SETU",
                "so": 300,
                "actual": 25,
                "source_file": "daily.xlsx",
                "manual_fob": False,
            }],
            [customer],
            {},
            date.fromisoformat(report_date),
            date.fromisoformat(report_date),
            actual_imported_dates={report_date},
            forecast_only_unimported_dates=True,
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["actual"], 25)

    def test_fob_forecast_from_sheet_is_visible_on_confirmed_actual_date(self):
        report_date = main._business_today().isoformat()
        customer = {
            "customer_key": "manualfob-blora-existing",
            "customer_name": "KANAKA",
            "operator": "BLORA",
            "is_fob_customer": False,
        }

        rows, unmapped = main.overlay_sales_order_forecast(
            [],
            [customer],
            {report_date: [{"customer": "KANAKA", "so": 1000}]},
            date.fromisoformat(report_date),
            date.fromisoformat(report_date),
            actual_imported_dates={report_date},
            forecast_only_unimported_dates=True,
        )

        self.assertEqual(unmapped, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["operator"], "BLORA")
        self.assertEqual(rows[0]["so"], 1000)
        self.assertEqual(rows[0]["actual"], 0)
        self.assertTrue(rows[0]["is_fob_customer"])
        self.assertTrue(rows[0]["actual_is_forecast"])

    def test_unmapped_sheet_customer_is_reported_on_confirmed_actual_date(self):
        report_date = main._business_today().isoformat()

        rows, unmapped = main.overlay_sales_order_forecast(
            [],
            [],
            {report_date: [{"customer": "KANAKA", "so": 1000}]},
            date.fromisoformat(report_date),
            date.fromisoformat(report_date),
            actual_imported_dates={report_date},
            forecast_only_unimported_dates=True,
        )

        self.assertEqual(rows, [])
        self.assertEqual(unmapped, ["KANAKA"])

    def test_duplicate_manual_fob_mappings_resolve_by_operator_and_date(self):
        first_date = main._business_today().isoformat()
        second_date = (main._business_today() + timedelta(days=1)).isoformat()
        existing_key = "manualfob-blora-date-entry"
        canonical_key = "manualfob-blora-canonical"
        customers = [
            {
                "customer_key": existing_key,
                "customer_name": "KANAKA",
                "operator": "BLORA",
            },
            {
                "customer_key": canonical_key,
                "customer_name": "KANAKA",
                "operator": "BLORA",
            },
        ]

        rows, _ = main.overlay_sales_order_forecast(
            [{
                "report_date": first_date,
                "customer_key": existing_key,
                "customer_name": "KANAKA",
                "operator": "BLORA",
                "so": 100,
                "actual": 25,
                "source_file": "manual-fob",
                "manual_fob": True,
            }],
            customers,
            {
                first_date: [{"customer": "KANAKA", "so": 100}],
                second_date: [{"customer": "KANAKA", "so": 150}],
            },
            date.fromisoformat(first_date),
            date.fromisoformat(second_date),
            forecast_only_unimported_dates=True,
        )

        by_date = {row["report_date"]: row for row in rows}
        self.assertEqual(set(by_date), {first_date, second_date})
        self.assertEqual(by_date[first_date]["actual"], 25)
        self.assertEqual(by_date[second_date]["customer_key"], canonical_key)

    def test_canonical_fob_mapping_resolves_before_legacy_entries_on_other_operators(self):
        report_date = main._business_today().isoformat()
        customers = [
            {
                "customer_key": "kanaka",
                "customer_name": "KANAKA",
                "operator": "BLORA",
                "is_fob_customer": True,
            },
            {
                "customer_key": "manualfob-kht-kanaka",
                "customer_name": "KANAKA",
                "operator": "KHT",
            },
        ]

        rows, unmapped = main.overlay_sales_order_forecast(
            [],
            customers,
            {report_date: [{"customer": "KANAKA", "so": 1000}]},
            date.fromisoformat(report_date),
            date.fromisoformat(report_date),
        )

        self.assertEqual(unmapped, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["customer_key"], "kanaka")
        self.assertEqual(rows[0]["operator"], "BLORA")

    def test_customer_off_date_preserves_kht_history_and_stops_future_forecast(self):
        customer = {
            "customer_key": "tomimoto",
            "customer_name": "TOMIMOTO",
            "operator": "KHT",
            "off_from_date": date(2026, 7, 1),
        }
        rows, unmapped = main.overlay_sales_order_forecast(
            [
                {
                    "report_date": "2026-06-30",
                    "customer_key": "tomimoto",
                    "customer_name": "TOMIMOTO",
                    "operator": "KHT",
                    "so": 100,
                    "actual": 80,
                    "manual_fob": False,
                },
                {
                    "report_date": "2026-07-01",
                    "customer_key": "tomimoto",
                    "customer_name": "TOMIMOTO",
                    "operator": "KHT",
                    "so": 200,
                    "actual": 150,
                    "manual_fob": False,
                },
            ],
            [customer],
            {
                "2026-06-30": [{"customer": "TOMIMOTO", "so": 110}],
                "2026-07-01": [{"customer": "TOMIMOTO", "so": 210}],
            },
            date(2026, 6, 30),
            date(2026, 7, 1),
            forecast_only_unimported_dates=True,
        )

        by_date = {row["report_date"]: row for row in rows}
        self.assertEqual(by_date["2026-06-30"]["operator"], "KHT")
        self.assertEqual(by_date["2026-06-30"]["actual"], 110)
        self.assertEqual(by_date["2026-07-01"]["operator"], "OFF")
        self.assertEqual(by_date["2026-07-01"]["so"], 0)
        self.assertEqual(by_date["2026-07-01"]["actual"], 0)
        self.assertEqual(unmapped, [])

    def test_off_date_keeps_confirmed_actuals_grouped_under_off(self):
        customer = {
            "customer_key": "tomimoto",
            "customer_name": "TOMIMOTO",
            "operator": "KHT",
            "off_from_date": "2026-07-01",
        }
        rows, _ = main.overlay_sales_order_forecast(
            [{
                "report_date": "2026-07-15",
                "customer_key": "tomimoto",
                "customer_name": "TOMIMOTO",
                "operator": "KHT",
                "so": 20,
                "actual": 15,
                "manual_fob": False,
            }],
            [customer],
            {"2026-07-15": [{"customer": "TOMIMOTO", "so": 99}]},
            date(2026, 7, 15),
            date(2026, 7, 15),
            actual_imported_dates={"2026-07-15"},
            forecast_only_unimported_dates=True,
        )

        self.assertEqual(rows[0]["operator"], "OFF")
        self.assertEqual(rows[0]["so"], 20)
        self.assertEqual(rows[0]["actual"], 15)
        self.assertFalse(rows[0]["actual_is_forecast"])

    def test_same_day_actual_import_is_not_confirmed(self):
        imported_dates = main._confirmed_actual_import_dates([
            {
                "report_date": date(2026, 11, 15),
                "imported_at": "2026-11-16T04:54:13",
            },
            {
                "report_date": date(2026, 11, 16),
                "imported_at": "2026-11-16T04:54:13",
            },
        ])

        self.assertEqual(imported_dates, {"2026-11-15"})

    def test_strict_forecast_ignores_import_markers_for_future_dates(self):
        future_date = main._business_today() + timedelta(days=14)
        report_date = future_date.isoformat()
        customer = {
            "customer_key": "platinum",
            "customer_name": "PLATINUM",
            "operator": "WUNUT",
        }

        rows, _ = main.overlay_sales_order_forecast(
            [{
                "report_date": report_date,
                "customer_key": "platinum",
                "customer_name": "PLATINUM",
                "operator": "WUNUT",
                "so": 0,
                "actual": 10000,
                "source_file": "stale-import.xlsx",
                "manual_fob": False,
            }],
            [customer],
            {report_date: [{"customer": "PLATINUM", "so": 5000}]},
            future_date,
            future_date,
            actual_imported_dates={report_date},
            forecast_only_unimported_dates=True,
        )

        self.assertEqual(rows[0]["so"], 5000)
        self.assertEqual(rows[0]["actual"], 5000)
        self.assertTrue(rows[0]["actual_is_forecast"])

    def test_parse_sales_order_sheet_with_indonesian_numbers(self):
        csv_text = (
            ",,,,,,\n"
            "REVISI,DATE,DAY,Total,CLIN,PENTAWIRA (KSO REN),KF\n"
            ",,,SO,SO,SO,SO\n"
            ",2-Nov-2026,,233.007,1.200,9.000,2.000\n"
            ',3-Nov-2026,,,"191095,3194",9.000,2.000\n'
        )

        result = main.parse_sales_order_spreadsheet(csv_text)

        self.assertEqual(
            result["2026-11-02"],
            [
                {"customer": "CLIN", "so": 1200},
                {"customer": "PENTAWIRA (KSO REN)", "so": 9000},
                {"customer": "KF", "so": 2000},
            ],
        )
        self.assertEqual(
            result["2026-11-03"][0],
            {"customer": "CLIN", "so": 191095.3194},
        )

    def test_parse_sales_order_sheet_rejects_invalid_values(self):
        csv_text = (
            "DATE,Customer A\n"
            "SO,SO\n"
            "2-Nov-2026,tidak valid\n"
        )
        with self.assertRaisesRegex(ValueError, "Nilai SO customer"):
            main.parse_sales_order_spreadsheet(csv_text)

    def test_parse_sales_order_gviz_response_preserves_spreadsheet_precision(self):
        response = {
            "status": "ok",
            "table": {
                "cols": [
                    {"label": "DATE", "type": "date"},
                    {"label": "Total SO", "type": "number"},
                    {"label": "CLIN SO", "type": "number"},
                    {"label": "HCI SO", "type": "number"},
                ],
                "rows": [{
                    "c": [
                        {"v": "Date(2026,10,2)"},
                        {"v": 233007.36780645157, "f": "233.007"},
                        {"v": 1199.5729032258068, "f": "1.200"},
                        {"v": 15600, "f": "15.600"},
                    ],
                }],
            },
        }
        response_text = (
            "/*O_o*/\ngoogle.visualization.Query.setResponse("
            f"{json.dumps(response)});"
        )

        result = main.parse_sales_order_gviz_response(response_text)

        self.assertEqual(
            result["2026-11-02"],
            [
                {"customer": "CLIN", "so": 1199.5729032258068},
                {"customer": "HCI", "so": 15600.0},
            ],
        )

    def test_parse_sales_order_gviz_response_rejects_invalid_customer_values(self):
        response = {
            "status": "ok",
            "table": {
                "cols": [
                    {"label": "DATE", "type": "date"},
                    {"label": "Customer A SO", "type": "number"},
                ],
                "rows": [{
                    "c": [{"v": "Date(2026,10,2)"}, {"v": "invalid"}],
                }],
            },
        }
        response_text = (
            "google.visualization.Query.setResponse("
            f"{json.dumps(response)});"
        )
        with self.assertRaisesRegex(ValueError, "Nilai SO customer"):
            main.parse_sales_order_gviz_response(response_text)

    def test_overlay_forecasts_zero_actuals_only_when_day_has_no_nonzero_actual(self):
        sales_rows = [{
            "report_date": "2026-11-03",
            "customer_key": "kf",
            "customer_name": "KF",
            "operator": "SETU",
            "so": 900,
            "actual": 12,
            "id": 7,
            "manual_fob": False,
        }, {
            "report_date": "2026-11-03",
            "customer_key": "pentawira",
            "customer_name": "PENTAWIRA",
            "operator": "KHT",
            "so": 0,
            "actual": 0,
            "id": 8,
            "manual_fob": False,
        }, {
            "report_date": "2026-11-04",
            "customer_key": "pentawira",
            "customer_name": "PENTAWIRA",
            "operator": "KHT",
            "so": 0,
            "actual": 0,
            "id": 9,
            "manual_fob": False,
        }]
        customers = [
            {"customer_key": "clin", "customer_name": "CLIN", "operator": "SETU"},
            {"customer_key": "pentawira", "customer_name": "PENTAWIRA", "operator": "KHT"},
            {"customer_key": "kf", "customer_name": "KF", "operator": "BLORA"},
        ]
        sales_orders = {
            "2026-11-01": [
                {"customer": "CLIN", "so": 750},
            ],
            "2026-11-02": [
                {"customer": "CLIN", "so": 1200},
                {"customer": "Missing Customer", "so": 50},
            ],
            "2026-11-03": [
                {"customer": "CLIN", "so": 1300},
                {"customer": "PENTAWIRA (KSO REN)", "so": 9000},
                {"customer": "KF", "so": 800},
            ],
            "2026-11-04": [
                {"customer": "PENTAWIRA", "so": 7000},
            ],
        }

        rows, unmapped = main.overlay_sales_order_forecast(
            sales_rows,
            customers,
            sales_orders,
            date(2026, 11, 1),
            date(2026, 11, 4),
        )
        by_customer_date = {
            (row["customer_key"], row["report_date"]): row
            for row in rows
        }

        self.assertEqual(by_customer_date[("clin", "2026-11-01")]["actual"], 750)
        self.assertTrue(by_customer_date[("clin", "2026-11-01")]["actual_is_forecast"])
        self.assertEqual(by_customer_date[("clin", "2026-11-02")]["actual"], 1200)
        self.assertEqual(by_customer_date[("clin", "2026-11-02")]["so"], 1200)
        self.assertTrue(by_customer_date[("clin", "2026-11-02")]["actual_is_forecast"])
        self.assertEqual(by_customer_date[("clin", "2026-11-03")]["actual"], 1300)
        self.assertTrue(by_customer_date[("clin", "2026-11-03")]["actual_is_forecast"])
        self.assertEqual(by_customer_date[("pentawira", "2026-11-03")]["actual"], 0)
        self.assertFalse(by_customer_date[("pentawira", "2026-11-03")]["actual_is_forecast"])
        self.assertEqual(by_customer_date[("pentawira", "2026-11-04")]["actual"], 7000)
        self.assertTrue(by_customer_date[("pentawira", "2026-11-04")]["actual_is_forecast"])
        self.assertEqual(by_customer_date[("kf", "2026-11-03")]["actual"], 12)
        self.assertFalse(by_customer_date[("kf", "2026-11-03")]["actual_is_forecast"])
        self.assertEqual(unmapped, ["Missing Customer"])

    def test_daily_forecast_uses_imported_values_on_imported_dates_and_so_otherwise(self):
        sales_rows = [{
            "report_date": "2026-11-15",
            "customer_key": "platinum",
            "customer_name": "PLATINUM",
            "operator": "WUNUT",
            "so": 4019000,
            "actual": 0,
            "source_file": "daily-sales.xlsx",
        }, {
            "report_date": "2026-11-15",
            "customer_key": "other",
            "customer_name": "OTHER",
            "operator": "SETU",
            "so": 1000,
            "actual": 500,
            "source_file": "daily-sales.xlsx",
        }, {
            "report_date": "2026-11-16",
            "customer_key": "platinum",
            "customer_name": "PLATINUM",
            "operator": "WUNUT",
            "so": 4020000,
            "actual": 120,
            "source_file": "planner.xlsx",
        }, {
            "report_date": "2026-11-16",
            "customer_key": "other",
            "customer_name": "OTHER",
            "operator": "SETU",
            "so": 1000,
            "actual": 500,
            "source_file": "planner.xlsx",
        }]
        customers = [
            {"customer_key": "platinum", "customer_name": "PLATINUM", "operator": "WUNUT"},
            {"customer_key": "other", "customer_name": "OTHER", "operator": "SETU"},
            {"customer_key": "new", "customer_name": "NEW", "operator": "KHT"},
        ]
        sales_orders = {
            "2026-11-15": [
                {"customer": "PLATINUM", "so": 999999},
                {"customer": "OTHER", "so": 8888},
                {"customer": "NEW", "so": 7777},
            ],
            "2026-11-16": [
                {"customer": "PLATINUM", "so": 999999},
            ],
            "2026-11-17": [
                {"customer": "PLATINUM", "so": 4030000},
            ],
        }

        rows, _ = main.overlay_sales_order_forecast(
            sales_rows,
            customers,
            sales_orders,
            date(2026, 11, 15),
            date(2026, 11, 17),
            actual_imported_dates={"2026-11-15"},
            preserve_imported_so=True,
            forecast_only_unimported_dates=True,
        )
        by_customer_date = {
            (row["customer_key"], row["report_date"]): row
            for row in rows
        }

        imported_platinum = by_customer_date[("platinum", "2026-11-15")]
        self.assertEqual(imported_platinum["so"], 4019000)
        self.assertEqual(imported_platinum["actual"], 0)
        self.assertFalse(imported_platinum["actual_is_forecast"])
        self.assertEqual(by_customer_date[("other", "2026-11-15")]["actual"], 500)
        self.assertFalse(by_customer_date[("other", "2026-11-15")]["actual_is_forecast"])
        self.assertNotIn(("new", "2026-11-15"), by_customer_date)

        unimported_forecast = by_customer_date[("platinum", "2026-11-16")]
        self.assertEqual(unimported_forecast["so"], 999999)
        self.assertEqual(unimported_forecast["actual"], 999999)
        self.assertTrue(unimported_forecast["actual_is_forecast"])
        stale_customer = by_customer_date[("other", "2026-11-16")]
        self.assertEqual(stale_customer["so"], 0)
        self.assertEqual(stale_customer["actual"], 0)
        self.assertFalse(stale_customer["actual_is_forecast"])

        sheet_forecast = by_customer_date[("platinum", "2026-11-17")]
        self.assertEqual(sheet_forecast["so"], 4030000)
        self.assertEqual(sheet_forecast["actual"], 4030000)
        self.assertTrue(sheet_forecast["actual_is_forecast"])

    def test_forecast_falls_back_to_sheet_when_stored_so_is_zero(self):
        sales_rows = [{
            "report_date": "2026-11-16",
            "customer_key": "platinum",
            "customer_name": "PLATINUM",
            "operator": "WUNUT",
            "so": 0,
            "actual": 120,
            "source_file": "daily-sales.xlsx",
            "manual_fob": False,
        }]
        customers = [{
            "customer_key": "platinum",
            "customer_name": "PLATINUM",
            "operator": "WUNUT",
        }]
        sales_orders = {
            "2026-11-16": [{"customer": "PLATINUM", "so": 300}],
        }

        rows, _ = main.overlay_sales_order_forecast(
            sales_rows,
            customers,
            sales_orders,
            date(2026, 11, 16),
            date(2026, 11, 16),
            preserve_imported_so=True,
            forecast_only_unimported_dates=True,
        )

        self.assertEqual(rows[0]["so"], 300)
        self.assertEqual(rows[0]["actual"], 300)
        self.assertTrue(rows[0]["actual_is_forecast"])

    def test_summary_override_preserves_only_configured_month_workbook_matrix(self):
        sales_rows = [
            {
                "report_date": "2026-10-16",
                "customer_key": "platinum",
                "customer_name": "PLATINUM",
                "operator": "WUNUT",
                "so": 300,
                "actual": 120,
                "source_file": "daily-sales.xlsx",
            },
            {
                "report_date": "2026-11-16",
                "customer_key": "platinum",
                "customer_name": "PLATINUM",
                "operator": "WUNUT",
                "so": 300,
                "actual": 120,
                "source_file": "daily-sales.xlsx",
            },
        ]
        customers = [
            {
                "customer_key": "platinum",
                "customer_name": "PLATINUM",
                "operator": "WUNUT",
            },
            {
                "customer_key": "new",
                "customer_name": "NEW",
                "operator": "WUNUT",
            },
        ]
        sales_orders = {
            "2026-10-16": [
                {"customer": "PLATINUM", "so": 500},
                {"customer": "NEW", "so": 700},
            ],
            "2026-11-16": [
                {"customer": "PLATINUM", "so": 500},
                {"customer": "NEW", "so": 700},
            ],
        }

        rows, _ = main.overlay_sales_order_forecast(
            sales_rows,
            customers,
            sales_orders,
            date(2026, 10, 16),
            date(2026, 11, 16),
            preserve_imported_so=True,
            forecast_only_unimported_dates=True,
            summary_override_months={"2026-11"},
        )
        by_customer_date = {
            (row["customer_key"], row["report_date"]): row
            for row in rows
        }

        self.assertEqual(by_customer_date[("platinum", "2026-10-16")]["so"], 500)
        self.assertEqual(by_customer_date[("platinum", "2026-10-16")]["actual"], 500)
        self.assertEqual(by_customer_date[("platinum", "2026-11-16")]["so"], 300)
        self.assertEqual(by_customer_date[("platinum", "2026-11-16")]["actual"], 300)
        self.assertIn(("new", "2026-10-16"), by_customer_date)
        self.assertNotIn(("new", "2026-11-16"), by_customer_date)


if __name__ == "__main__":
    unittest.main()
