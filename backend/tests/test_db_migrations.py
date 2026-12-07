import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import db


class MigrationConnection:
    def __init__(self, columns):
        self.columns = set(columns)
        self.nullability = {column: "NO" for column in columns}
        self.statements = []

    def execute(self, statement, parameters=None):
        self.statements.append(statement)
        if "information_schema.COLUMNS" in statement:
            return SimpleNamespace(
                fetchall=lambda: [
                    {
                        "COLUMN_NAME": column,
                        "IS_NULLABLE": self.nullability.get(column, "NO"),
                    }
                    for column in self.columns
                ]
            )
        if "MODIFY COLUMN" in statement:
            column_name = statement.split("MODIFY COLUMN ", 1)[1].split()[0]
            self.nullability[column_name] = "YES"
            return SimpleNamespace()
        column_name = statement.split("ADD COLUMN ", 1)[1].split()[0]
        self.columns.add(column_name)
        self.nullability[column_name] = "YES" if " NULL" in statement else "NO"
        return SimpleNamespace()


class DatabaseMigrationTests(unittest.TestCase):
    def test_customer_off_date_migration_adds_missing_column(self):
        connection = MigrationConnection({"customer_key", "operator"})

        db._ensure_customer_off_date_column(connection)

        self.assertIn("off_from_date", connection.columns)
        self.assertEqual(
            sum("ALTER TABLE customers" in statement for statement in connection.statements),
            1,
        )

    def test_customer_off_date_migration_preserves_existing_column(self):
        connection = MigrationConnection(
            {"customer_key", "operator", "off_from_date"}
        )

        db._ensure_customer_off_date_column(connection)

        self.assertEqual(
            sum("ALTER TABLE customers" in statement for statement in connection.statements),
            0,
        )

    def test_customer_fob_migration_adds_marker_column(self):
        connection = MigrationConnection({"customer_key", "operator"})

        db._ensure_customer_fob_column(connection)

        self.assertIn("is_fob_customer", connection.columns)
        self.assertIn(
            "ALTER TABLE customers ADD COLUMN is_fob_customer BOOLEAN NOT NULL DEFAULT FALSE",
            connection.statements,
        )

    def test_contract_date_migration_adds_missing_columns_only(self):
        connection = MigrationConnection({"proposal_number"})

        db._ensure_sph_contract_date_columns(connection)

        self.assertIn("start_date", connection.columns)
        self.assertIn("end_date", connection.columns)
        self.assertEqual(
            sum("ALTER TABLE sph_proposals" in statement for statement in connection.statements),
            2,
        )

    def test_contract_date_migration_preserves_existing_columns(self):
        connection = MigrationConnection({"start_date", "end_date"})

        db._ensure_sph_contract_date_columns(connection)

        self.assertEqual(
            sum("ALTER TABLE sph_proposals" in statement for statement in connection.statements),
            0,
        )

    def test_sph_offer_details_migration_adds_missing_column(self):
        connection = MigrationConnection({"proposal_number"})

        db._ensure_sph_offer_details_column(connection)

        self.assertIn("offer_details", connection.columns)
        self.assertEqual(
            sum("ALTER TABLE sph_proposals" in statement for statement in connection.statements),
            1,
        )

    def test_sph_offer_details_migration_preserves_existing_column(self):
        connection = MigrationConnection({"proposal_number", "offer_details"})

        db._ensure_sph_offer_details_column(connection)

        self.assertEqual(
            sum("ALTER TABLE sph_proposals" in statement for statement in connection.statements),
            0,
        )

    def test_sph_sm3_volume_migration_adds_missing_columns_only(self):
        connection = MigrationConnection({"proposal_number", "volume_min_sm3"})

        db._ensure_sph_sm3_volume_columns(connection)

        self.assertIn("volume_min_sm3", connection.columns)
        self.assertIn("volume_max_sm3", connection.columns)
        self.assertEqual(
            sum("ALTER TABLE sph_proposals" in statement for statement in connection.statements),
            1,
        )

    def test_sph_mmbtu_volume_migration_makes_existing_columns_nullable(self):
        connection = MigrationConnection({"volume_min", "volume_max"})

        db._ensure_sph_mmbtu_volume_columns_nullable(connection)

        self.assertEqual(connection.nullability["volume_min"], "YES")
        self.assertEqual(connection.nullability["volume_max"], "YES")
        self.assertEqual(
            sum("MODIFY COLUMN" in statement for statement in connection.statements),
            2,
        )

    def test_sph_mmbtu_volume_migration_preserves_nullable_columns(self):
        connection = MigrationConnection({"volume_min", "volume_max"})
        connection.nullability.update({"volume_min": "YES", "volume_max": "YES"})

        db._ensure_sph_mmbtu_volume_columns_nullable(connection)

        self.assertEqual(
            sum("MODIFY COLUMN" in statement for statement in connection.statements),
            0,
        )


if __name__ == "__main__":
    unittest.main()
