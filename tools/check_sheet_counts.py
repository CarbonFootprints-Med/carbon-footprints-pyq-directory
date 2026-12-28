
from pathlib import Path
import openpyxl

source_folder = Path("source_files")

for workbook_path in source_folder.glob("*.xlsx"):

    if workbook_path.name.startswith("~$"):
        continue

    print("\nWORKBOOK:", workbook_path.name)

    workbook = openpyxl.load_workbook(
        workbook_path,
        read_only=True,
        data_only=True
    )

    for sheet_name in workbook.sheetnames:

        if "summary" in sheet_name.lower():
            continue

        if "unit-wise" in sheet_name.lower():
            continue

        sheet = workbook[sheet_name]

        count = sum(
            1 for row in sheet.iter_rows(
                min_row=2,
                min_col=1,
                max_col=1,
                values_only=True
            )
            if row[0] is not None
            and not (
                 isinstance(row[0], str)
                 and row[0].strip().lower().startswith("note:")
             )
        )

        print(f"{sheet_name}: {count}")

    workbook.close()

print("\nWORKSHEET COUNT CHECK COMPLETE")
