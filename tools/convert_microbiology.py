import json
import re
from pathlib import Path

import openpyxl


# ============================================================
# Carbon Footprint | PYQ Directory
# Microbiology full-dataset converter
#
# Reads the original Excel workbooks and creates two separate
# JSON datasets. Original workbooks are never modified.
# ============================================================


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE_FOLDER = PROJECT_ROOT / "source_files"
OUTPUT_FOLDER = PROJECT_ROOT / "local_data" / "subjects" / "microbiology"

NEET_FILE = SOURCE_FOLDER / "Microbiology_NEET_PG_2018-2026 updates(2).xlsx"
INI_FILE = SOURCE_FOLDER / "Microbiology_INI-CET_AIIMS_2017-2026(1).xlsx"

NEET_OUTPUT = OUTPUT_FOLDER / "neet-pg.internal.json"
INI_OUTPUT = OUTPUT_FOLDER / "ini-cet.internal.json"

EXPECTED_HEADERS = [
    "s.no.",
    "year",
    "unit",
    "topic",
    "concept tested",
    "image based",
    "marrow q id",
    "marrow q link",
    "review later",
]

# Each entry identifies one question-bearing worksheet.
# The expected counts come from the completed workbook audit.
NEET_SHEETS = [
    ("Micro NEET 2026", "NEET 2026", 14),
    ("Micro NEET 2025", "NEET 2025", 13),
    ("Micro NEET 2024", "NEET 2024", 24),
    ("Micro NEET 2023", "NEET 2023", 13),
    ("Micro NEET 2022", "NEET 2022", 11),
    ("Micro NEET 2021", "NEET 2021", 11),
    ("Micro NEET 2020", "NEET 2020", 20),
    ("Micro NEET 2019", "NEET 2019", 23),
    ("Micro NEET 2018", "NEET 2018", 18),
]

INI_SHEETS = [
    ("Micro INI-CET 2026", "INI-CET 2026", 16),
    ("Micro INI-CET 2025", "INI-CET 2025", 33),
    ("Micro INI-CET 2024", "INI-CET 2024", 37),
    ("Micro INI-CET 2023", "INI-CET 2023", 34),
    ("Micro INI-CET 2022", "INI-CET 2022", 45),
    ("Micro INI-CET 2021", "INI-CET 2021", 25),
    ("Micro AIIMS 2020", "AIIMS 2020", 37),
    ("Micro AIIMS 2019", "AIIMS 2019", 19),
    ("Micro AIIMS 2018", "AIIMS 2018", 24),
    ("Micro AIIMS 2017", "AIIMS 2017", 28),
]


def clean_blank(value):
    """Convert blank Excel cells into None, which JSON writes as null."""
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    return value


def get_year(source_year):
    """Extract the four-digit year while preserving sourceYear separately."""
    match = re.search(r"\b(20\d{2})\b", str(source_year))
    if not match:
        raise ValueError(f"Cannot identify a four-digit year in: {source_year!r}")
    return int(match.group(1))


def get_image_flag(value, sheet_name, source_sno):
    """Convert the source Yes/No value into a real Python boolean."""
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized == "yes":
            return True
        if normalized == "no":
            return False

    raise ValueError(
        f"Invalid image-based value in {sheet_name}, "
        f"S.No. {source_sno}: {value!r}"
    )


def get_serial_number(value, sheet_name):
    """Validate and convert the original Excel serial number."""
    if isinstance(value, bool):
        raise ValueError(f"Invalid S.No. in {sheet_name}: {value!r}")

    try:
        number = int(value)
        if float(value) != number or number < 1:
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError(f"Invalid S.No. in {sheet_name}: {value!r}")

    return number


def get_unique_id(exam, source_year, serial_number):
    """Generate the approved internal ID for a source record."""
    year = get_year(source_year)

    if exam == "neet-pg":
        prefix = f"neet-pg-{year}"
    elif "AIIMS" in str(source_year).upper():
        prefix = f"ini-cet-aiims-{year}"
    elif exam == "ini-cet":
        prefix = f"ini-cet-{year}"
    else:
        raise ValueError(f"Unsupported exam type: {exam!r}")

    return f"{prefix}-{serial_number:03d}"


def find_header_row(sheet, sheet_name):
    """Find the row containing all expected source column headings."""
    for row_number, row in enumerate(
        sheet.iter_rows(min_row=1, max_row=10, values_only=True),
        start=1,
    ):
        headers = [
            str(value).strip().lower() if value is not None else ""
            for value in row
        ]

        if all(header in headers for header in EXPECTED_HEADERS):
            # Reject ambiguous duplicate headings.
            if any(headers.count(header) != 1 for header in EXPECTED_HEADERS):
                raise ValueError(f"Duplicate expected column heading in {sheet_name}")

            return row_number, {
                header: headers.index(header) for header in EXPECTED_HEADERS
            }

    raise ValueError(f"Expected column headings not found in {sheet_name}")


def read_sheet_records(workbook, sheet_name, expected_source_year, exam, expected_count):
    """Read and validate every question record from one year-wise sheet."""
    if sheet_name not in workbook.sheetnames:
        raise ValueError(f"Required worksheet is missing: {sheet_name}")

    sheet = workbook[sheet_name]
    header_row, column_map = find_header_row(sheet, sheet_name)

    records = []
    seen_serial_numbers = set()

    for row in sheet.iter_rows(min_row=header_row + 1, values_only=True):
        raw_sno = row[column_map["s.no."]]

         # Skip blank rows and explanatory note rows.
        if clean_blank(raw_sno) is None:
                continue

        if (
                isinstance(raw_sno, str)
                and raw_sno.strip().lower().startswith("note:")
            ):
                continue

        source_sno = get_serial_number(raw_sno, sheet_name)

        if source_sno in seen_serial_numbers:
            raise ValueError(
                f"Repeated S.No. {source_sno} in worksheet {sheet_name}"
            )
        seen_serial_numbers.add(source_sno)

        source_year = clean_blank(row[column_map["year"]])
        if source_year is None:
            raise ValueError(
                f"Missing source year in {sheet_name}, S.No. {source_sno}"
            )

        if str(source_year).strip() != expected_source_year:
            raise ValueError(
                f"Unexpected source year in {sheet_name}, S.No. {source_sno}: "
                f"expected {expected_source_year!r}, got {source_year!r}"
            )

        year = get_year(source_year)
        is_aiims = "AIIMS" in str(source_year).upper()

        if exam == "neet-pg":
            year_label = str(year)
        elif is_aiims:
            year_label = f"{year} AIIMS"
        else:
            year_label = str(year)

        unit = clean_blank(row[column_map["unit"]])
        topic = clean_blank(row[column_map["topic"]])
        concept = clean_blank(row[column_map["concept tested"]])
        marrow_id = clean_blank(row[column_map["marrow q id"]])

        # These fields were confirmed as essential during workbook audit.
        for field_name, field_value in [
            ("Unit", unit),
            ("Topic", topic),
            ("Concept", concept),
            ("Marrow ID", marrow_id),
        ]:
            if field_value is None:
                raise ValueError(
                    f"Missing {field_name} in {sheet_name}, S.No. {source_sno}"
                )

        record = {
            "id": get_unique_id(exam, source_year, source_sno),
            "exam": exam,
            "subject": "microbiology",
            "sourceSNo": source_sno,
            "sourceYear": source_year,
            "year": year,
            "yearLabel": year_label,
            "unit": unit,
            "topic": topic,
            "concept": concept,
            "imageBased": get_image_flag(
                row[column_map["image based"]], sheet_name, source_sno
            ),
            "marrowId": marrow_id,
            "marrowLink": clean_blank(row[column_map["marrow q link"]]),
            # Retained in the internal dataset. The public interface
            # must deliberately omit this field.
            "reviewLater": clean_blank(row[column_map["review later"]]),
        }

        records.append(record)

    if len(records) != expected_count:
        raise ValueError(
            f"Record-count mismatch in {sheet_name}: "
            f"expected {expected_count}, found {len(records)}"
        )

    return records


def build_dataset(workbook, sheet_specs, exam, source_workbook_name, expected_total):
    """Read all specified sheets and assemble one examination dataset."""
    all_records = []

    print(f"\nChecking {exam} worksheets:")

    for sheet_name, expected_source_year, expected_count in sheet_specs:
        sheet_records = read_sheet_records(
            workbook=workbook,
            sheet_name=sheet_name,
            expected_source_year=expected_source_year,
            exam=exam,
            expected_count=expected_count,
        )
        all_records.extend(sheet_records)
        print(f"  PASS  {sheet_name}: {len(sheet_records)} records")

    if len(all_records) != expected_total:
        raise ValueError(
            f"{exam} total mismatch: expected {expected_total}, "
            f"found {len(all_records)}"
        )

    years = [record["year"] for record in all_records]

    dataset = {
        "schemaVersion": "1.0",
        "exam": exam,
        "subject": "microbiology",
        "sourceWorkbook": source_workbook_name,
        "recordCount": len(all_records),
        "yearRange": {
            "from": min(years),
            "to": max(years),
        },
        "records": all_records,
    }

    return dataset


def validate_combined_datasets(neet_dataset, ini_dataset):
    """Run cross-dataset checks before writing either output file."""
    neet_records = neet_dataset["records"]
    ini_records = ini_dataset["records"]
    all_records = neet_records + ini_records

    if len(neet_records) != 147:
        raise ValueError(f"Final NEET PG count is not 147: {len(neet_records)}")

    if len(ini_records) != 298:
        raise ValueError(f"Final INI-CET count is not 298: {len(ini_records)}")

    if len(all_records) != 445:
        raise ValueError(f"Combined count is not 445: {len(all_records)}")

    all_ids = [record["id"] for record in all_records]
    if len(all_ids) != len(set(all_ids)):
        raise ValueError("Duplicate internal record IDs detected")

    if any(record["exam"] != "neet-pg" for record in neet_records):
        raise ValueError("Unexpected exam value in NEET PG dataset")

    if any(record["exam"] != "ini-cet" for record in ini_records):
        raise ValueError("Unexpected exam value in INI-CET dataset")

    aiims_records = [
        record for record in ini_records
        if "AIIMS" in str(record["sourceYear"]).upper()
    ]

    if len(aiims_records) != 108:
        raise ValueError(
            f"Historical AIIMS count mismatch: expected 108, "
            f"found {len(aiims_records)}"
        )

    for record in aiims_records:
        expected_label = f'{record["year"]} AIIMS'
        if record["yearLabel"] != expected_label:
            raise ValueError(
                f"Incorrect AIIMS yearLabel for {record['id']}: "
                f"{record['yearLabel']!r}"
            )
        if record["exam"] != "ini-cet":
            raise ValueError(f"AIIMS record has incorrect exam: {record['id']}")

    # Repeated Marrow IDs are allowed and intentionally preserved.
    marrow_ids = [record["marrowId"] for record in all_records]
    repeated_marrow_ids = sorted({
        marrow_id for marrow_id in marrow_ids
        if marrow_ids.count(marrow_id) > 1
    })

    print("\nCross-dataset validation:")
    print("  PASS  NEET PG record count: 147")
    print("  PASS  INI-CET record count: 298")
    print("  PASS  Combined record count: 445")
    print("  PASS  Unique internal IDs:", len(set(all_ids)))
    print("  PASS  Historical AIIMS records:", len(aiims_records))
    print("  INFO  Repeated Marrow IDs preserved:", repeated_marrow_ids)

    return all_records


def write_json_safely(dataset, output_path):
    """Write one JSON file without overwriting an existing file."""
    temporary_path = output_path.with_suffix(output_path.suffix + ".tmp")

    with open(temporary_path, "w", encoding="utf-8") as file:
        json.dump(dataset, file, indent=4, ensure_ascii=False)
        file.write("\n")

    return temporary_path


def main():
    print("CARBON FOOTPRINT | MICROBIOLOGY FULL CONVERSION")
    print("------------------------------------------------")

    for file_path in [NEET_FILE, INI_FILE]:
        if not file_path.exists():
            raise FileNotFoundError(f"Source workbook not found: {file_path}")

    # Protect existing final datasets from accidental replacement.
    existing_outputs = [
        path for path in [NEET_OUTPUT, INI_OUTPUT] if path.exists()
    ]
    if existing_outputs:
        paths = "\n".join(str(path) for path in existing_outputs)
        raise FileExistsError(
            "The following output file(s) already exist. "
            "Nothing was overwritten:\n" + paths
        )

    neet_workbook = openpyxl.load_workbook(
        NEET_FILE, read_only=True, data_only=True
    )
    ini_workbook = openpyxl.load_workbook(
        INI_FILE, read_only=True, data_only=True
    )

    temporary_files = []

    try:
        neet_dataset = build_dataset(
            workbook=neet_workbook,
            sheet_specs=NEET_SHEETS,
            exam="neet-pg",
            source_workbook_name=NEET_FILE.name,
            expected_total=147,
        )

        ini_dataset = build_dataset(
            workbook=ini_workbook,
            sheet_specs=INI_SHEETS,
            exam="ini-cet",
            source_workbook_name=INI_FILE.name,
            expected_total=298,
        )

        validate_combined_datasets(neet_dataset, ini_dataset)

        # All source and record checks have passed. Only now prepare outputs.
        OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

        temporary_files.append(
            (write_json_safely(neet_dataset, NEET_OUTPUT), NEET_OUTPUT)
        )
        temporary_files.append(
            (write_json_safely(ini_dataset, INI_OUTPUT), INI_OUTPUT)
        )

        # Recheck destinations immediately before moving the temporary files.
        if NEET_OUTPUT.exists() or INI_OUTPUT.exists():
            raise FileExistsError(
                "An output file appeared during conversion. "
                "No existing output was replaced."
            )

        for temporary_path, final_path in temporary_files:
            temporary_path.replace(final_path)

        print("\nFULL CONVERSION SUCCESSFUL")
        print("--------------------------")
        print("NEET PG internal JSON:", NEET_OUTPUT)
        print("INI-CET internal JSON:", INI_OUTPUT)
        print("Total records generated: 445")
        print("Original Excel workbooks were not modified.")
        print("Note: reviewLater is retained internally and must not be")
        print("      exposed by the public website interface.")

    finally:
        neet_workbook.close()
        ini_workbook.close()

        # Remove temporary files left behind if writing or validation fails.
        for temporary_path, _ in temporary_files:
            if temporary_path.exists():
                temporary_path.unlink()


if __name__ == "__main__":
    main()
