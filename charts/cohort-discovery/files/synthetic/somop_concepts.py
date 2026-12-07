import csv
import pathlib
import re
import sys

DOMAINS_BY_TABLE = {
    "PERSON": {"gender_concept_id": "Gender", "race_concept_id": "Race", "ethnicity_concept_id": "Ethnicity"},
    "CONDITION_OCCURRENCE": {"condition_concept_id": "Condition"},
    "DRUG_EXPOSURE": {"drug_concept_id": "Drug"},
    "MEASUREMENT": {"measurement_concept_id": "Measurement", "unit_concept_id": "Unit", "value_as_concept_id": "Meas Value"},
    "OBSERVATION": {"observation_concept_id": "Observation"},
    "PROCEDURE_OCCURRENCE": {"procedure_concept_id": "Procedure"},
    "SPECIMEN": {"specimen_concept_id": "Specimen"},
    "DEATH": {"cause_concept_id": "Condition", "death_type_concept_id": "Type Concept"},
}

CONCEPT_COLUMNS = [
    "concept_id", "concept_name", "domain_id", "vocabulary_id", "concept_class_id",
    "standard_concept", "concept_code", "valid_start_date", "valid_end_date", "invalid_reason",
]

COMMENTED_CONCEPT = re.compile(r"concept_id:\s*(\d+)\s*#\s*(.+?)\s*$", re.MULTILINE)
LIST_ITEM_START = re.compile(r"^\s*-\s", re.MULTILINE)
ITEM_CONCEPT_ID = re.compile(r"(?<!\w)concept_id:\s*(\d+)")
ITEM_CONCEPT_NAME = re.compile(r"(?<!\w)concept_name:\s*(.+?)\s*$", re.MULTILINE)
NO_MATCHING_CONCEPT = "0"


def unquoted(value):
    value = value.split(" #", 1)[0].strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def names_from_config(config_path):
    text = pathlib.Path(config_path).read_text()
    names = {concept_id: name for concept_id, name in COMMENTED_CONCEPT.findall(text)}
    for item in LIST_ITEM_START.split(text):
        concept_id = ITEM_CONCEPT_ID.search(item)
        concept_name = ITEM_CONCEPT_NAME.search(item)
        if concept_id and concept_name:
            names[concept_id.group(1)] = unquoted(concept_name.group(1))
    return names


def domains_from_tables(data_dir):
    domains = {}
    for table, domain_by_column in DOMAINS_BY_TABLE.items():
        path = pathlib.Path(data_dir) / f"{table}.csv"
        if not path.exists():
            continue
        with open(path, newline="") as file:
            for row in csv.DictReader(file, delimiter="\t"):
                for column, domain in domain_by_column.items():
                    concept_id = row.get(column) or NO_MATCHING_CONCEPT
                    if concept_id != NO_MATCHING_CONCEPT:
                        domains.setdefault(concept_id, domain)
    return domains


def write_concepts(config_path, data_dir):
    names = names_from_config(config_path)
    domains = domains_from_tables(data_dir)
    with open(pathlib.Path(data_dir) / "CONCEPT.csv", "w", newline="") as file:
        writer = csv.writer(file, delimiter="\t", lineterminator="\n")
        writer.writerow(CONCEPT_COLUMNS)
        for concept_id in sorted(domains, key=int):
            domain = domains[concept_id]
            name = names.get(concept_id, f"somop concept {concept_id}")
            writer.writerow([concept_id, name, domain, "somop", domain, "S", concept_id, "1970-01-01", "2099-12-31", ""])
    return len(domains)


if __name__ == "__main__":
    count = write_concepts(sys.argv[1], sys.argv[2])
    print(f"somop-concepts: wrote {count} concept(s) to {sys.argv[2]}/CONCEPT.csv")
