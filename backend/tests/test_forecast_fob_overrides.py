import asyncio
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main


class FakeRequest:
    session = {"username": main.APP_USERNAME}

    def __init__(self, payload=None):
        self.payload = payload or {}

    async def json(self):
        return self.payload


class MemoryForecastFobOverrides:
    def __init__(self):
        self.overrides = {}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, statement, parameters=None):
        if statement.startswith("SELECT is_fob_customer FROM customers"):
            return SimpleNamespace(fetchone=lambda: {"is_fob_customer": True})

        if statement.startswith("INSERT INTO forecast_fob_overrides"):
            if "VALUES(%s,%s,0,0,TRUE,%s)" in statement:
                report_date, customer_key, _ = parameters
                override = {"so": 0.0, "actual": 0.0, "is_hidden": True}
            else:
                report_date, customer_key, so, actual, _ = parameters
                override = {"so": so, "actual": actual, "is_hidden": False}
            self.overrides[(report_date, customer_key)] = override
            return SimpleNamespace(rowcount=1)

        raise AssertionError(f"Unexpected SQL in test: {statement}")


class ForecastFobOverrideTests(unittest.TestCase):
    def test_edit_saves_local_values_and_unhides_override(self):
        database = MemoryForecastFobOverrides()
        request = FakeRequest({
            "date": "2026-12-07",
            "customer_key": "customer-fob",
            "so": 125,
            "actual": 110,
        })

        with patch.object(main, "db", return_value=database):
            result = asyncio.run(main.save_forecast_fob_override(request))

        self.assertEqual(result, {"ok": True, "diff": -15.0})
        self.assertEqual(
            database.overrides[("2026-12-07", "customer-fob")],
            {"so": 125.0, "actual": 110.0, "is_hidden": False},
        )

    def test_delete_persists_date_specific_hidden_override(self):
        database = MemoryForecastFobOverrides()

        with patch.object(main, "db", return_value=database):
            result = main.hide_forecast_fob_override(
                FakeRequest(),
                report_date="2026-12-07",
                customer_key="customer-fob",
            )

        self.assertEqual(result, {"ok": True, "hidden": True})
        self.assertTrue(database.overrides[("2026-12-07", "customer-fob")]["is_hidden"])

    def test_hidden_override_hides_only_forecast_not_confirmed_actual(self):
        override = {
            "report_date": "2026-12-07",
            "customer_key": "customer-fob",
            "is_hidden": True,
            "so": 0,
            "actual": 0,
        }
        forecast_row = {
            "report_date": "2026-12-07",
            "customer_key": "customer-fob",
            "is_fob_customer": True,
            "actual_is_forecast": True,
        }
        confirmed_row = {**forecast_row, "actual_is_forecast": False, "actual": 40}

        self.assertEqual(
            main.apply_forecast_fob_overrides([forecast_row], [override]),
            [],
        )
        self.assertEqual(
            main.apply_forecast_fob_overrides(
                [forecast_row],
                [override],
                actual_imported_dates={"2026-12-07"},
            ),
            [],
        )
        self.assertEqual(
            main.apply_forecast_fob_overrides(
                [confirmed_row],
                [override],
                actual_imported_dates={"2026-12-07"},
            ),
            [confirmed_row],
        )

    def test_local_values_replace_only_forecast_values(self):
        row = {
            "report_date": "2026-12-07",
            "customer_key": "customer-fob",
            "is_fob_customer": True,
            "actual_is_forecast": True,
            "so": 100,
            "actual": 100,
            "diff": 0,
        }
        override = {
            "report_date": "2026-12-07",
            "customer_key": "customer-fob",
            "is_hidden": False,
            "so": 75,
            "actual": 60,
        }

        result = main.apply_forecast_fob_overrides([row], [override])

        self.assertEqual((result[0]["so"], result[0]["actual"], result[0]["diff"]), (75, 60, -15))
        self.assertFalse(result[0]["actual_is_forecast"])
        self.assertTrue(result[0]["actual_is_forecast_override"])
        self.assertEqual(row["so"], 100)

    def test_local_zero_actual_is_not_a_forecast_after_admin_edit(self):
        row = {
            "report_date": "2026-12-07",
            "customer_key": "customer-fob",
            "is_fob_customer": True,
            "actual_is_forecast": True,
            "so": 100,
            "actual": 100,
            "diff": 0,
        }
        override = {
            "report_date": "2026-12-07",
            "customer_key": "customer-fob",
            "is_hidden": False,
            "so": 75,
            "actual": 0,
        }

        result = main.apply_forecast_fob_overrides([row], [override])

        self.assertEqual(result[0]["actual"], 0)
        self.assertFalse(result[0]["actual_is_forecast"])
        self.assertTrue(result[0]["actual_is_forecast_override"])

    def test_local_values_override_forecast_on_imported_date_but_not_confirmed_actual(self):
        forecast_row = {
            "report_date": "2026-12-01",
            "customer_key": "customer-fob",
            "is_fob_customer": True,
            "actual_is_forecast": True,
            "so": 1000,
            "actual": 0,
            "diff": -1000,
        }
        confirmed_row = {
            **forecast_row,
            "actual_is_forecast": False,
            "actual": 450,
            "diff": -550,
        }
        override = {
            "report_date": "2026-12-01",
            "customer_key": "customer-fob",
            "is_hidden": False,
            "so": 800,
            "actual": 300,
        }

        result = main.apply_forecast_fob_overrides(
            [forecast_row, confirmed_row],
            [override],
            actual_imported_dates={"2026-12-01"},
        )

        self.assertEqual((result[0]["so"], result[0]["actual"], result[0]["diff"]), (800, 300, -500))
        self.assertFalse(result[0]["actual_is_forecast"])
        self.assertTrue(result[0]["actual_is_forecast_override"])
        self.assertEqual(result[1], confirmed_row)

    def test_rejects_negative_local_values(self):
        with self.assertRaises(main.HTTPException) as invalid:
            asyncio.run(main.save_forecast_fob_override(FakeRequest({
                "date": "2026-12-07",
                "customer_key": "customer-fob",
                "so": -1,
                "actual": 0,
            })))

        self.assertEqual(invalid.exception.status_code, 400)

