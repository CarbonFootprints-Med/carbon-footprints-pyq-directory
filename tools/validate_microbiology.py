
from pathlib import Path
import openpyxl

# Locate the main project folder
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Locate the folder containing our original Excel files
SOURCE_DIR = PROJECT_ROOT / "source_files"

# Define the two source workbooks
WORKBOOKS = {
    "NEET PG": "Microbiology_NEET_PG_2018-2026 updates(2).xlsx",
    "INI-CET": "Microbiology_INI-CET_AIIMS_2017-2026(1).xlsx"
}

print("=" * 55)
print("CARBON FOOTPRINT | MICROBIOLOGY DATA VALIDATION")
print("=" * 55)

# Check whether Python can locate and open both workbooks
for exam, filename in WORKBOOKS.items():

    file_path = SOURCE_DIR / filename

    print(f"\nChecking: {exam}")

    if not file_path.exists():
        print("ERROR: Excel file not found!")
        print("Expected location:", file_path)
        continue

    try:
        workbook = openpyxl.load_workbook(
            file_path,
            read_only=True,
            data_only=True
        )

        print("SUCCESS: Workbook opened!")
        print("Sheets found:", len(workbook.sheetnames))

        for sheet_name in workbook.sheetnames:
            print(" -", sheet_name)

        workbook.close()

    except Exception as error:
        print("ERROR:", error)

print("\n" + "=" * 55)
print("INITIAL WORKBOOK CHECK COMPLETED")
print("=" * 55)

# --------------------------------------------------
# STEP 2: COUNT QUESTION RECORDS IN EACH WORKBOOK
# --------------------------------------------------

print("\n")
print("=" * 55)
print("QUESTION RECORD COUNT VALIDATION")
print("=" * 55)

EXPECTED_TOTALS = {
    "NEET PG": 147,
    "INI-CET": 298
}

SHEET_PREFIXES = {
    "NEET PG": ("Micro NEET",),
    "INI-CET": ("Micro INI-CET", "Micro AIIMS")
}

for exam, filename in WORKBOOKS.items():

    file_path = SOURCE_DIR / filename

    workbook = openpyxl.load_workbook(
        file_path,
        read_only=True,
        data_only=True
    )

    total_questions = 0

    print(f"\n{exam}")

    for sheet_name in workbook.sheetnames:

        # Select only year-wise question sheets
        if not sheet_name.startswith(SHEET_PREFIXES[exam]):
            continue

        sheet = workbook[sheet_name]
        question_count = 0

        # Read rows, skipping the header
        for row in sheet.iter_rows(
            min_row=2,
            values_only=True
        ):
            serial_number = row[0]

            # Actual question rows have a numeric serial number
            if isinstance(serial_number, (int, float)):
                question_count += 1

        total_questions += question_count

        print(f"  {sheet_name}: {question_count} questions")

    print(f"  TOTAL: {total_questions}")
    print(f"  EXPECTED: {EXPECTED_TOTALS[exam]}")

    if total_questions == EXPECTED_TOTALS[exam]:
        print("  RESULT: PASS")
    else:
        print("  RESULT: CHECK REQUIRED")

    workbook.close()

print("\n" + "=" * 55)
print("QUESTION COUNT CHECK COMPLETED")
print("=" * 55)

# --------------------------------------------------
# STEP 3: VALIDATE EXCEL COLUMN HEADERS
# --------------------------------------------------

print("\n")
print("=" * 55)
print("EXCEL COLUMN STRUCTURE VALIDATION")
print("=" * 55)

EXPECTED_HEADERS = (
    "S.No.",
    "Year",
    "Unit",
    "Topic",
    "concept tested",
    "image based",
    "marrow Q id",
    "marrow Q link",
    "review later"
)

all_sheets_passed = True
total_sheets_checked = 0

for exam, filename in WORKBOOKS.items():

    file_path = SOURCE_DIR / filename

    workbook = openpyxl.load_workbook(
        file_path,
        read_only=True,
        data_only=True
    )

    print(f"\n{exam}")

    for sheet_name in workbook.sheetnames:

        # Ignore Summary and Unit-wise sheets
        if not sheet_name.startswith(SHEET_PREFIXES[exam]):
            continue

        sheet = workbook[sheet_name]

        actual_headers = tuple(
            cell.value
            for cell in next(
                sheet.iter_rows(
                    min_row=1,
                    max_row=1
                )
            )
        )

        total_sheets_checked += 1

        if actual_headers == EXPECTED_HEADERS:
            print(f"  PASS: {sheet_name}")
        else:
            all_sheets_passed = False
            print(f"  FAIL: {sheet_name}")
            print("  Expected:", EXPECTED_HEADERS)
            print("  Found:   ", actual_headers)

    workbook.close()

print("\n" + "=" * 55)
print("SHEETS CHECKED:", total_sheets_checked)

if all_sheets_passed and total_sheets_checked == 19:
    print("RESULT: ALL 19 SHEETS PASSED")
else:
    print("RESULT: CHECK REQUIRED")

print("=" * 55)

# --------------------------------------------------
# STEP 4: VALIDATE INDIVIDUAL QUESTION RECORDS
# --------------------------------------------------

print("\n")
print("=" * 55)
print("INDIVIDUAL QUESTION DATA VALIDATION")
print("=" * 55)

REQUIRED_FIELDS = {
    0: "S.No.",
    1: "Year",
    2: "Unit",
    3: "Topic",
    4: "concept tested"
}

total_records = 0
missing_fields = {}
invalid_image_values = []
missing_marrow_ids = 0
blank_marrow_links = 0
blank_review_later = 0

for exam, filename in WORKBOOKS.items():

    file_path = SOURCE_DIR / filename

    workbook = openpyxl.load_workbook(
        file_path,
        read_only=True,
        data_only=True
    )

    print(f"\nChecking {exam}...")

    for sheet_name in workbook.sheetnames:

        if not sheet_name.startswith(SHEET_PREFIXES[exam]):
            continue

        sheet = workbook[sheet_name]

        for row_number, row in enumerate(
            sheet.iter_rows(
                min_row=2,
                values_only=True
            ),
            start=2
        ):

            # Skip explanatory rows and non-question rows
            serial_number = row[0]

            if not isinstance(serial_number, (int, float)):
                continue

            total_records += 1

            # Check essential fields
            for column_index, field_name in REQUIRED_FIELDS.items():

                value = row[column_index]

                if value is None or (
                    isinstance(value, str) and not value.strip()
                ):
                    key = f"{exam} | {sheet_name} | {field_name}"
                    missing_fields[key] = (
                        missing_fields.get(key, 0) + 1
                    )

            # Check image-based values
            image_value = row[5]

            if not isinstance(image_value, str) or (
                image_value.strip().lower() not in ("yes", "no")
            ):
                invalid_image_values.append(
                    f"{exam} | {sheet_name} | Row {row_number}: {image_value}"
                )

            # Count missing Marrow IDs
            if row[6] is None or (
                isinstance(row[6], str) and not row[6].strip()
            ):
                missing_marrow_ids += 1

            # Count expected blank fields
            if row[7] is None or (
                isinstance(row[7], str) and not row[7].strip()
            ):
                blank_marrow_links += 1

            if row[8] is None or (
                isinstance(row[8], str) and not row[8].strip()
            ):
                blank_review_later += 1

    workbook.close()

print("\n" + "-" * 55)
print("VALIDATION SUMMARY")
print("-" * 55)

print("Total question records:", total_records)

print("\nMissing essential fields:")

if missing_fields:
    for field, count in missing_fields.items():
        print(f"  {field}: {count}")
else:
    print("  None found")

print("\nInvalid image-based values:", len(invalid_image_values))

for issue in invalid_image_values:
    print(" ", issue)

print("\nMissing Marrow IDs:", missing_marrow_ids)
print("Blank Marrow links:", blank_marrow_links)
print("Blank Review Later fields:", blank_review_later)

print("\n" + "=" * 55)
print("INDIVIDUAL DATA VALIDATION COMPLETED")
print("=" * 55)

# --------------------------------------------------
# STEP 5: DUPLICATE MARROW ID AND UNIQUE ID CHECK
# --------------------------------------------------

import re

print("\n")
print("=" * 55)
print("DUPLICATE MARROW ID VALIDATION")
print("=" * 55)

marrow_occurrences = {}
generated_ids = {}
duplicate_record_ids = []

for exam, filename in WORKBOOKS.items():

    file_path = SOURCE_DIR / filename

    workbook = openpyxl.load_workbook(
        file_path,
        read_only=True,
        data_only=True
    )

    for sheet_name in workbook.sheetnames:

        if not sheet_name.startswith(SHEET_PREFIXES[exam]):
            continue

        sheet = workbook[sheet_name]

        for row_number, row in enumerate(
            sheet.iter_rows(min_row=2, values_only=True),
            start=2
        ):

            serial_number = row[0]

            if not isinstance(serial_number, (int, float)):
                continue

            source_year = str(row[1]).strip()

            # Preserve AIIMS identity in the generated ID
            year_identity = re.sub(
                r"[^a-z0-9]+",
                "-",
                source_year.lower()
            ).strip("-")

            record_id = (
                f"{exam.lower().replace(' ', '-')}-"
                f"{year_identity}-"
                f"{int(serial_number):03d}"
            )

            location = (
                f"{sheet_name} | "
                f"Excel row {row_number} | "
                f"Serial number {serial_number}"
            )

            # Track generated record IDs
            if record_id in generated_ids:
                duplicate_record_ids.append(record_id)
            else:
                generated_ids[record_id] = location

            # Track Marrow IDs
            marrow_id = row[6]

            if marrow_id is not None and str(marrow_id).strip():
                marrow_id = str(marrow_id).strip()

                key = (exam, marrow_id)

                marrow_occurrences.setdefault(key, []).append(
                    location
                )

    workbook.close()

print("\nREPEATED MARROW IDS:")

duplicate_count = 0

for (exam, marrow_id), locations in marrow_occurrences.items():

    if len(locations) > 1:
        duplicate_count += 1

        print(f"\n{exam}: {marrow_id}")
        for location in locations:
            print("  -", location)

if duplicate_count == 0:
    print("No repeated Marrow IDs found.")

print("\n" + "-" * 55)
print("GENERATED RECORD ID VALIDATION")

print("Total generated IDs:", len(generated_ids))
print("Duplicate generated IDs:", len(duplicate_record_ids))

if duplicate_record_ids:
    for record_id in duplicate_record_ids:
        print("  DUPLICATE:", record_id)
else:
    print("All generated record IDs are unique.")

print("\n" + "=" * 55)
print("DUPLICATE ID CHECK COMPLETED")
print("=" * 55)

# --------------------------------------------------
# STEP 6: VALIDATE EXAM AND YEAR CLASSIFICATION
# --------------------------------------------------

print("\n")
print("=" * 55)
print("EXAM AND YEAR CLASSIFICATION VALIDATION")
print("=" * 55)

classification_errors = []
total_classified = 0

for exam, filename in WORKBOOKS.items():

    file_path = SOURCE_DIR / filename

    workbook = openpyxl.load_workbook(
        file_path,
        read_only=True,
        data_only=True
    )

    for sheet_name in workbook.sheetnames:

        if not sheet_name.startswith(SHEET_PREFIXES[exam]):
            continue

        sheet = workbook[sheet_name]

        for row_number, row in enumerate(
            sheet.iter_rows(min_row=2, values_only=True),
            start=2
        ):

            serial_number = row[0]

            if not isinstance(serial_number, (int, float)):
                continue

            source_year = str(row[1]).strip()

            # Expected examination category
            expected_exam = (
                "neet-pg" if exam == "NEET PG" else "ini-cet"
            )

            # Extract numeric year
            year_match = re.search(r"\b(20\d{2})\b", source_year)

            if year_match is None:
                classification_errors.append(
                    f"{sheet_name}, row {row_number}: "
                    f"Cannot identify year in {source_year}"
                )
                continue

            expected_year = int(year_match.group(1))

            # Create website year label
            if source_year.upper().startswith("AIIMS"):
                expected_label = f"{expected_year} AIIMS"
            else:
                expected_label = str(expected_year)

            # Verify sheet identity against original year
            if exam == "NEET PG" and not source_year.upper().startswith("NEET"):
                classification_errors.append(
                    f"{sheet_name}, row {row_number}: "
                    f"Unexpected NEET PG year: {source_year}"
                )

            if exam == "INI-CET" and not (
                source_year.upper().startswith("INI-CET")
                or source_year.upper().startswith("AIIMS")
            ):
                classification_errors.append(
                    f"{sheet_name}, row {row_number}: "
                    f"Unexpected INI-CET year: {source_year}"
                )

            # Check the numeric year against the sheet name
            sheet_year_match = re.search(r"\b(20\d{2})\b", sheet_name)

            if (
                sheet_year_match is None
                or int(sheet_year_match.group(1)) != expected_year
            ):
                classification_errors.append(
                    f"{sheet_name}, row {row_number}: "
                    f"Sheet year does not match {source_year}"
                )

            # Verify the historical AIIMS identity
            if source_year.upper().startswith("AIIMS"):
                if expected_label != f"{expected_year} AIIMS":
                    classification_errors.append(
                        f"{sheet_name}, row {row_number}: "
                        "AIIMS year label is incorrect"
                    )

            total_classified += 1

    workbook.close()

print("\nRecords checked:", total_classified)
print("Classification errors:", len(classification_errors))

if classification_errors:
    for error in classification_errors:
        print("  ERROR:", error)
else:
    print("All examination and year classifications are valid.")

print("\n" + "=" * 55)
print("CLASSIFICATION VALIDATION COMPLETED")
print("=" * 55)

