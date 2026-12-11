import importlib.util
import pathlib
import sys
import unittest

sys.dont_write_bytecode = True
SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts/database-secret.py"
spec = importlib.util.spec_from_file_location("database_secret", SCRIPT)
database_secret = importlib.util.module_from_spec(spec)
spec.loader.exec_module(database_secret)


class BunnySettingsFromUri(unittest.TestCase):
    def test_every_part_of_the_uri_becomes_a_bunny_setting(self):
        settings = database_secret.bunny_settings("postgresql://reader:pw@host.docker.internal:5435/CPRD?schema=omop")

        self.assertEqual(settings, {
            "DATASOURCE_DB_DRIVERNAME": "postgresql",
            "DATASOURCE_DB_HOST": "host.docker.internal",
            "DATASOURCE_DB_PORT": "5435",
            "DATASOURCE_DB_DATABASE": "CPRD",
            "DATASOURCE_DB_USERNAME": "reader",
            "DATASOURCE_DB_PASSWORD": "pw",
            "DATASOURCE_DB_SCHEMA": "omop",
        })

    def test_a_percent_encoded_username_and_password_are_decoded(self):
        settings = database_secret.bunny_settings("postgresql://read%40er:p%40ss%2Fw%3Ard@db/omop")

        self.assertEqual(settings["DATASOURCE_DB_USERNAME"], "read@er")
        self.assertEqual(settings["DATASOURCE_DB_PASSWORD"], "p@ss/w:rd")

    def test_the_port_defaults_to_5432_and_the_schema_to_public(self):
        settings = database_secret.bunny_settings("postgres://reader:pw@db/omop")

        self.assertEqual(settings["DATASOURCE_DB_PORT"], "5432")
        self.assertEqual(settings["DATASOURCE_DB_SCHEMA"], "public")

    def test_a_scheme_other_than_postgres_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "postgresql://"):
            database_secret.bunny_settings("mysql://reader:pw@db/omop")

    def test_a_uri_missing_a_part_bunny_needs_is_rejected_without_echoing_it(self):
        for uri in ("postgresql://db/omop", "postgresql://reader:secret-pw@db", "postgresql://reader:secret-pw@/omop"):
            with self.subTest(uri=uri.replace("secret-pw", "***")):
                with self.assertRaises(ValueError) as raised:
                    database_secret.bunny_settings(uri)
                self.assertNotIn("secret-pw", str(raised.exception))


class SecretManifest(unittest.TestCase):
    def test_the_settings_go_in_string_data_of_a_named_secret(self):
        manifest = database_secret.secret_manifest("cprd-db", {"DATASOURCE_DB_HOST": "db"})

        self.assertEqual(manifest["kind"], "Secret")
        self.assertEqual(manifest["metadata"]["name"], "cprd-db")
        self.assertEqual(manifest["stringData"], {"DATASOURCE_DB_HOST": "db"})


if __name__ == "__main__":
    unittest.main()
