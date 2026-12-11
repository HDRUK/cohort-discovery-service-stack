import csv
import pathlib
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "charts/cohort-discovery/files/synthetic"))

import somop_concepts

CONFIG = """\
person:
  genders:
    - concept_id: 8507 # male
      p: 0.5
    - concept_id: 8532
      p: 0.5
drug_exposure:
  items:
    - concept_id: 3955321 # Pfizer - SARS-CoV-2 vaccine
      p: 1.0
"""


def write_table(data_dir, name, rows):
    with open(data_dir / f"{name}.csv", "w", newline="") as file:
        writer = csv.writer(file, delimiter="\t")
        writer.writerows(rows)


def concepts(data_dir):
    with open(data_dir / "CONCEPT.csv", newline="") as file:
        return {row["concept_id"]: row for row in csv.DictReader(file, delimiter="\t")}


class WriteConcepts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = pathlib.Path(self.tmp.name)
        self.config = self.data_dir / "config.yaml"
        self.config.write_text(CONFIG)

    def tearDown(self):
        self.tmp.cleanup()

    def test_every_concept_in_the_generated_tables_gets_a_row_in_its_domain(self):
        write_table(self.data_dir, "PERSON", [
            ["person_id", "gender_concept_id", "race_concept_id", "ethnicity_concept_id"],
            ["1", "8507", "8527", "0"],
            ["2", "8532", "8527", "0"],
        ])
        write_table(self.data_dir, "DRUG_EXPOSURE", [
            ["drug_exposure_id", "person_id", "drug_concept_id"],
            ["1", "1", "3955321"],
        ])
        write_table(self.data_dir, "MEASUREMENT", [
            ["measurement_id", "measurement_concept_id", "unit_concept_id", "value_as_concept_id"],
            ["1", "3004410", "8554", "4328749"],
        ])

        somop_concepts.write_concepts(self.config, self.data_dir)

        self.assertEqual(
            {concept_id: row["domain_id"] for concept_id, row in concepts(self.data_dir).items()},
            {
                "8507": "Gender", "8532": "Gender", "8527": "Race", "3955321": "Drug",
                "3004410": "Measurement", "8554": "Unit", "4328749": "Meas Value",
            },
        )

    def test_names_come_from_the_config_comments_or_fall_back_to_the_id(self):
        write_table(self.data_dir, "PERSON", [["person_id", "gender_concept_id"], ["1", "8507"], ["2", "8532"]])
        write_table(self.data_dir, "DRUG_EXPOSURE", [["drug_concept_id"], ["3955321"]])

        somop_concepts.write_concepts(self.config, self.data_dir)

        rows = concepts(self.data_dir)
        self.assertEqual(rows["8507"]["concept_name"], "male")
        self.assertEqual(rows["3955321"]["concept_name"], "Pfizer - SARS-CoV-2 vaccine")
        self.assertEqual(rows["8532"]["concept_name"], "somop concept 8532")

    def test_names_come_from_concept_name_keys_before_comments(self):
        self.config.write_text("""\
specimen:
  items:
    - concept_id: 4332531 # comment name
      concept_name: Urine cytologic material
      p: 0.40
    - concept_name: "Upper respiratory tract cytologic material"
      concept_id: 4006635
      unit_concept_id: 8554
      p: 0.20
""")
        write_table(self.data_dir, "SPECIMEN", [["specimen_concept_id"], ["4332531"], ["4006635"]])

        somop_concepts.write_concepts(self.config, self.data_dir)

        rows = concepts(self.data_dir)
        self.assertEqual(rows["4332531"]["concept_name"], "Urine cytologic material")
        self.assertEqual(rows["4006635"]["concept_name"], "Upper respiratory tract cytologic material")

    def test_rows_match_the_layout_omop_lite_loads(self):
        write_table(self.data_dir, "DRUG_EXPOSURE", [["drug_concept_id"], ["3955321"]])

        somop_concepts.write_concepts(self.config, self.data_dir)

        with open(self.data_dir / "CONCEPT.csv", newline="") as file:
            header, row = list(csv.reader(file, delimiter="\t"))
        self.assertEqual(header, [
            "concept_id", "concept_name", "domain_id", "vocabulary_id", "concept_class_id",
            "standard_concept", "concept_code", "valid_start_date", "valid_end_date", "invalid_reason",
        ])
        self.assertEqual(row, [
            "3955321", "Pfizer - SARS-CoV-2 vaccine", "Drug", "somop", "Drug",
            "S", "3955321", "1970-01-01", "2099-12-31", "",
        ])

    def test_a_concept_used_in_two_places_gets_one_row_from_the_first_table(self):
        write_table(self.data_dir, "CONDITION_OCCURRENCE", [["condition_concept_id"], ["4306655"]])
        write_table(self.data_dir, "DEATH", [["person_id", "cause_concept_id", "death_type_concept_id"], ["1", "4306655", "32519"]])

        somop_concepts.write_concepts(self.config, self.data_dir)

        rows = concepts(self.data_dir)
        self.assertEqual(rows["4306655"]["domain_id"], "Condition")
        self.assertEqual(rows["32519"]["domain_id"], "Type Concept")

    def test_running_again_rewrites_the_same_file(self):
        write_table(self.data_dir, "DRUG_EXPOSURE", [["drug_concept_id"], ["3955321"]])

        somop_concepts.write_concepts(self.config, self.data_dir)
        first = (self.data_dir / "CONCEPT.csv").read_text()
        somop_concepts.write_concepts(self.config, self.data_dir)

        self.assertEqual((self.data_dir / "CONCEPT.csv").read_text(), first)


if __name__ == "__main__":
    unittest.main()
