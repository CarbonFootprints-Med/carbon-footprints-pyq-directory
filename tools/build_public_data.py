"""Build public Microbiology JSON from local canonical datasets."""

import json
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
INTERNAL_FOLDER = PROJECT_ROOT / "local_data" / "subjects" / "microbiology"
PUBLIC_FOLDER = PROJECT_ROOT / "data" / "subjects" / "microbiology"

PUBLIC_FIELDS = (
    "id",
    "exam",
    "subject",
    "sourceSNo",
    "sourceYear",
    "year",
    "yearLabel",
    "unit",
    "topic",
    "concept",
    "imageBased",
    "marrowId",
    "marrowLink",
)

DATASETS = (
    ("neet-pg", "neet-pg.internal.json", "neet-pg.json", 147),
    ("ini-cet", "ini-cet.internal.json", "ini-cet.json", 298),
)
EXPECTED_TOTAL = 445
EXPECTED_AIIMS_RECORDS = 108


def load_internal_dataset(exam, filename, expected_count):
    """Load and validate one internal dataset without skipping records."""
    path = INTERNAL_FOLDER / filename
    if not path.is_file():
        raise ValueError(f"Required internal dataset is missing: {path}")

    try:
        with path.open("r", encoding="utf-8") as file:
            dataset = json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot read valid JSON from {path}: {error}") from error

    if not isinstance(dataset, dict):
        raise ValueError(f"Internal dataset must be a JSON object: {path}")
    if dataset.get("exam") != exam:
        raise ValueError(
            f"Unexpected exam in {path}: expected {exam!r}, "
            f"found {dataset.get('exam')!r}"
        )
    if dataset.get("subject") != "microbiology":
        raise ValueError(f"Unexpected subject in {path}")

    records = dataset.get("records")
    if not isinstance(records, list):
        raise ValueError(f"The records field must be a list in {path}")
    if len(records) != expected_count:
        raise ValueError(
            f"Record-count mismatch in {path}: expected {expected_count}, "
            f"found {len(records)}"
        )
    if dataset.get("recordCount") != expected_count:
        raise ValueError(
            f"Declared recordCount mismatch in {path}: "
            f"expected {expected_count}, found {dataset.get('recordCount')!r}"
        )

    seen_ids = set()
    for index, record in enumerate(records, start=1):
        context = f"{path}, record {index}"
        if not isinstance(record, dict):
            raise ValueError(f"Record must be a JSON object in {context}")

        missing_fields = [field for field in PUBLIC_FIELDS if field not in record]
        if missing_fields:
            raise ValueError(
                f"Missing required public field(s) in {context}: "
                + ", ".join(missing_fields)
            )

        record_id = record["id"]
        if not isinstance(record_id, str) or not record_id:
            raise ValueError(f"Record ID must be a non-empty string in {context}")
        if record_id in seen_ids:
            raise ValueError(f"Duplicate record ID {record_id!r} in {path}")
        seen_ids.add(record_id)

        if record["exam"] != exam:
            raise ValueError(
                f"Unexpected exam value for {record_id}: {record['exam']!r}"
            )
        if not isinstance(record["sourceYear"], str) or not record["sourceYear"]:
            raise ValueError(f"Missing sourceYear for {record_id}")
        if not isinstance(record["yearLabel"], str) or not record["yearLabel"]:
            raise ValueError(f"Missing yearLabel for {record_id}")
        if not isinstance(record["marrowId"], str) or not record["marrowId"]:
            raise ValueError(f"Missing Marrow ID for {record_id}")

    return dataset


def validate_aiims_labels(datasets):
    """Check historical AIIMS records retain the approved label identity."""
    aiims_records = []
    for exam, dataset in datasets.items():
        for record in dataset["records"]:
            source_is_aiims = "AIIMS" in record["sourceYear"].upper()
            label_is_aiims = "AIIMS" in record["yearLabel"].upper()
            if source_is_aiims:
                if exam != "ini-cet":
                    raise ValueError(
                        f"Historical AIIMS record is not INI-CET: {record['id']}"
                    )
                expected_label = f"{record['year']} AIIMS"
                if record["yearLabel"] != expected_label:
                    raise ValueError(
                        f"Incorrect historical AIIMS label for {record['id']}: "
                        f"expected {expected_label!r}, "
                        f"found {record['yearLabel']!r}"
                    )
                aiims_records.append(record)
            elif label_is_aiims:
                raise ValueError(
                    f"AIIMS year label has no AIIMS source year: {record['id']}"
                )

    if len(aiims_records) != EXPECTED_AIIMS_RECORDS:
        raise ValueError(
            f"Historical AIIMS count mismatch: expected "
            f"{EXPECTED_AIIMS_RECORDS}, found {len(aiims_records)}"
        )
    return aiims_records


def create_public_records(records, source_path):
    """Project records onto the explicit public field allowlist."""
    public_records = [
        {field: record[field] for field in PUBLIC_FIELDS}
        for record in records
    ]

    for index, record in enumerate(public_records, start=1):
        missing_fields = [field for field in PUBLIC_FIELDS if field not in record]
        if missing_fields:
            raise ValueError(
                f"Generated public record {index} from {source_path} is missing "
                + ", ".join(missing_fields)
            )
        if "reviewLater" in record:
            raise ValueError(
                f"Internal field reviewLater found in generated public record "
                f"{index} from {source_path}"
            )

    return public_records


def write_json_safely(path, dataset):
    """Write a JSON output through a temporary file, then replace it."""
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    try:
        with temporary_path.open("w", encoding="utf-8", newline="\n") as file:
            json.dump(dataset, file, indent=2, ensure_ascii=False)
            file.write("\n")
        temporary_path.replace(path)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def main():
    try:
        internal_datasets = {}
        public_datasets = {}
        aiims_records = []

        for exam, internal_filename, output_filename, expected_count in DATASETS:
            dataset = load_internal_dataset(exam, internal_filename, expected_count)
            internal_datasets[exam] = dataset
            public_datasets[exam] = {
                "schemaVersion": dataset.get("schemaVersion", "1.0"),
                "exam": exam,
                "subject": "microbiology",
                "recordCount": expected_count,
                "yearRange": dataset.get("yearRange"),
                "records": create_public_records(
                    dataset["records"], INTERNAL_FOLDER / internal_filename
                ),
            }

        total_records = sum(
            len(dataset["records"]) for dataset in internal_datasets.values()
        )
        if total_records != EXPECTED_TOTAL:
            raise ValueError(
                f"Combined record-count mismatch: expected {EXPECTED_TOTAL}, "
                f"found {total_records}"
            )

        aiims_records = validate_aiims_labels(internal_datasets)
        for exam, dataset in public_datasets.items():
            for record in dataset["records"]:
                if "reviewLater" in record:
                    raise ValueError(
                        f"Internal field reviewLater found in public {exam} data"
                    )

        PUBLIC_FOLDER.mkdir(parents=True, exist_ok=True)
        for exam, _, output_filename, _ in DATASETS:
            write_json_safely(
                PUBLIC_FOLDER / output_filename,
                public_datasets[exam],
            )

        print(f"NEET PG records generated: {len(public_datasets['neet-pg']['records'])}")
        print(f"INI-CET records generated: {len(public_datasets['ini-cet']['records'])}")
        print(f"Total records generated: {total_records}")
        print(
            "Historical AIIMS labels preserved: "
            f"YES ({len(aiims_records)} records)"
        )
        print("reviewLater absent from public JSON: YES")
        print("Output locations:")
        for _, _, output_filename, _ in DATASETS:
            print(f"  {PUBLIC_FOLDER / output_filename}")
        return 0
    except (OSError, ValueError, TypeError) as error:
        print(f"ERROR: public data generation failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
