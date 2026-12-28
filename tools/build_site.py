"""Assemble the complete static website from tracked public sources."""

import json
import argparse
import shutil
import sys
import uuid
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DATA_FOLDER = PROJECT_ROOT / "data" / "subjects" / "microbiology"
REGISTRY_PATH = PROJECT_ROOT / "data" / "subjects" / "index.json"
SOURCE_INDEX = PROJECT_ROOT / "index.html"
SOURCE_ASSETS = PROJECT_ROOT / "src"
OUTPUT_FOLDER = PROJECT_ROOT / "dist"

EXPECTED_EXAMS = (
    ("neet-pg", "neet-pg.json", 147),
    ("ini-cet", "ini-cet.json", 298),
)
PUBLIC_RECORD_FIELDS = {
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
}
EXPECTED_AIIMS_COUNT = 108


def read_json(path):
    """Read one required JSON file and provide a clear path-specific error."""
    if not path.is_file():
        raise ValueError(f"Required public source file is missing: {path}")
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot read valid JSON from {path}: {error}") from error


def validate_registry(path):
    registry = read_json(path)
    if not isinstance(registry, dict):
        raise ValueError(f"Subject registry must be a JSON object: {path}")

    exam_ids = sorted(exam.get("id") for exam in registry.get("exams", []))
    if exam_ids != ["ini-cet", "neet-pg"]:
        raise ValueError("Subject registry must contain NEET PG and INI-CET only")

    subjects = registry.get("subjects")
    if not isinstance(subjects, list):
        raise ValueError("Subject registry must contain a subjects list")
    subject = next(
        (entry for entry in subjects if entry.get("id") == "microbiology"),
        None,
    )
    if not subject or subject.get("available") is not True:
        raise ValueError("Microbiology must be available in the subject registry")
    if subject.get("dataPath") != "./microbiology/":
        raise ValueError(
            "Microbiology dataPath must be relative to the subject registry"
        )


def validate_public_datasets(data_folder):
    aiims_records = []

    for exam, filename, expected_count in EXPECTED_EXAMS:
        path = data_folder / filename
        dataset = read_json(path)
        if not isinstance(dataset, dict):
            raise ValueError(f"Public dataset must be a JSON object: {path}")
        if dataset.get("exam") != exam or dataset.get("subject") != "microbiology":
            raise ValueError(f"Unexpected exam or subject in {path}")

        records = dataset.get("records")
        if not isinstance(records, list) or not records:
            raise ValueError(f"Public dataset has no records: {path}")
        if len(records) != expected_count or dataset.get("recordCount") != expected_count:
            raise ValueError(
                f"Record-count mismatch in {path}: expected {expected_count}, "
                f"found {len(records)}"
            )

        seen_ids = set()
        for index, record in enumerate(records, start=1):
            if not isinstance(record, dict):
                raise ValueError(f"Record {index} is not an object in {path}")
            if set(record) != PUBLIC_RECORD_FIELDS:
                missing = sorted(PUBLIC_RECORD_FIELDS - set(record))
                extra = sorted(set(record) - PUBLIC_RECORD_FIELDS)
                raise ValueError(
                    f"Public field mismatch in {path}, record {index}; "
                    f"missing={missing}, unexpected={extra}"
                )
            if "reviewLater" in record:
                raise ValueError(f"Internal reviewLater field found in {path}")
            if record.get("exam") != exam:
                raise ValueError(f"Wrong exam value in {path}, record {index}")
            record_id = record.get("id")
            if not isinstance(record_id, str) or not record_id:
                raise ValueError(f"Invalid ID in {path}, record {index}")
            if record_id in seen_ids:
                raise ValueError(f"Duplicate ID {record_id!r} in {path}")
            seen_ids.add(record_id)

            if "AIIMS" in record["sourceYear"].upper():
                if exam != "ini-cet":
                    raise ValueError(f"Historical AIIMS record is not INI-CET: {record_id}")
                if record["yearLabel"] != f"{record['year']} AIIMS":
                    raise ValueError(f"Historical AIIMS label is invalid: {record_id}")
                aiims_records.append(record)
            elif "AIIMS" in record["yearLabel"].upper():
                raise ValueError(f"AIIMS label has no AIIMS source year: {record_id}")

    if len(aiims_records) != EXPECTED_AIIMS_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_AIIMS_COUNT} historical AIIMS records, "
            f"found {len(aiims_records)}"
        )
    return aiims_records


def assemble_site(staging_folder):
    """Copy only the entry page, frontend assets, registry, and public data."""
    if not SOURCE_INDEX.is_file():
        raise ValueError(f"Website entry file is missing: {SOURCE_INDEX}")
    if not SOURCE_ASSETS.is_dir():
        raise ValueError(f"Frontend assets folder is missing: {SOURCE_ASSETS}")

    shutil.copy2(SOURCE_INDEX, staging_folder / "index.html")
    shutil.copytree(SOURCE_ASSETS, staging_folder / "src")

    target_subjects = staging_folder / "data" / "subjects"
    target_microbiology = target_subjects / "microbiology"
    target_microbiology.mkdir(parents=True)
    shutil.copy2(REGISTRY_PATH, target_subjects / "index.json")
    for _, filename, _ in EXPECTED_EXAMS:
        shutil.copy2(PUBLIC_DATA_FOLDER / filename, target_microbiology / filename)


def validate_site_folder(site_folder):
    """Verify the staged static site is complete and contains public data only."""
    required_files = (
        site_folder / "index.html",
        site_folder / "src" / "styles" / "main.css",
        site_folder / "src" / "scripts" / "main.js",
        site_folder / "src" / "scripts" / "data-loader.js",
        site_folder / "data" / "subjects" / "index.json",
    )
    missing = [path for path in required_files if not path.is_file()]
    if missing:
        raise ValueError(
            "Staged website is missing required files: "
            + ", ".join(str(path) for path in missing)
        )

    validate_registry(site_folder / "data" / "subjects" / "index.json")
    validate_public_datasets(site_folder / "data" / "subjects" / "microbiology")

    private_files = [
        path
        for path in site_folder.rglob("*")
        if path.is_file()
        and (
            path.name.endswith(".internal.json")
            or path.suffix.lower() == ".xlsx"
            or "local_data" in path.parts
            or "source_files" in path.parts
        )
    ]
    if private_files:
        raise ValueError(
            "Staged website includes private source files: "
            + ", ".join(str(path) for path in private_files)
        )


def replace_output(staging_folder, output_folder):
    """Swap in the validated site while preserving the previous output as backup."""
    backup_folder = None
    if output_folder.exists():
        if not output_folder.is_dir():
            raise ValueError(f"Build output path is not a directory: {output_folder}")
        backup_folder = output_folder.with_name(
            f".{output_folder.name}-backup-{uuid.uuid4().hex}"
        )
        output_folder.replace(backup_folder)

    try:
        staging_folder.replace(output_folder)
    except OSError:
        if backup_folder is not None and backup_folder.exists():
            try:
                backup_folder.replace(output_folder)
            except OSError as restore_error:
                raise OSError(
                    f"New site could not be installed and previous output could not "
                    f"be restored. Previous output remains at {backup_folder}: "
                    f"{restore_error}"
                )
        raise

    return backup_folder


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Build the static website from tracked public sources."
    )
    parser.add_argument(
        "--output",
        default=OUTPUT_FOLDER.relative_to(PROJECT_ROOT).as_posix(),
        help="Output directory (relative paths are resolved from the project root; default: dist).",
    )
    return parser.parse_args(argv)


def main(argv=None):
    staging_folder = None
    try:
        args = parse_args(argv)
        output_folder = Path(args.output).expanduser()
        if not output_folder.is_absolute():
            output_folder = PROJECT_ROOT / output_folder
        output_folder = output_folder.resolve()

        validate_registry(REGISTRY_PATH)
        validate_public_datasets(PUBLIC_DATA_FOLDER)

        output_folder.parent.mkdir(parents=True, exist_ok=True)
        staging_folder = output_folder.with_name(
            f".{output_folder.name}-build-{uuid.uuid4().hex}"
        )
        staging_folder.mkdir()
        assemble_site(staging_folder)

        validate_site_folder(staging_folder)
        backup_folder = replace_output(staging_folder, output_folder)
        staging_folder = None

        validate_site_folder(output_folder)

        print("Static website build successful.")
        print("Output directory:", output_folder)
        print("Entry point:", output_folder / "index.html")
        print("Registry:", output_folder / "data" / "subjects" / "index.json")
        print("Public datasets:")
        for _, filename, count in EXPECTED_EXAMS:
            print(f"  {output_folder / 'data' / 'subjects' / 'microbiology' / filename}: {count}")
        print(f"Total public records: {sum(count for _, _, count in EXPECTED_EXAMS)}")
        print(f"Historical AIIMS labels preserved: {EXPECTED_AIIMS_COUNT}")
        print("Internal datasets and source workbooks are not copied.")
        if backup_folder is not None:
            print("Previous site preserved at:", backup_folder)
        return 0
    except (OSError, ValueError, TypeError) as error:
        print(f"ERROR: site build failed: {error}", file=sys.stderr)
        return 1
    finally:
        if staging_folder is not None and staging_folder.exists():
            shutil.rmtree(staging_folder)


if __name__ == "__main__":
    raise SystemExit(main())
