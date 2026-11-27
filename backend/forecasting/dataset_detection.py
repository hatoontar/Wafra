
from pathlib import Path

import pandas as pd


CROP_SOURCE_COLUMNS = {
    "السنة",
    "اسم المحصول",
    "عدد الطلبات",
}

CATEGORY_SOURCE_COLUMNS = {
    "السنوات",
    "الأشهر",
    "المنطقة",
    "المنتجات",
    "حزم المنتج",
    "حجم المنتجات",
    "السعر بالريال",
}


def _matches_schema(file_path, expected_columns, skiprows=0,
                    remove_unnamed=False):
    """Check whether the CSV header matches a supported source schema."""

    try:
        df = pd.read_csv(
            file_path,
            encoding="utf-8-sig",
            skiprows=skiprows,
            nrows=0,
        )
    except (pd.errors.ParserError, pd.errors.EmptyDataError,
            UnicodeError):
        return False

    if remove_unnamed:
        df = df.loc[
            :, ~df.columns.astype(str).str.startswith("Unnamed")
        ]

    columns = df.columns.astype(str).str.strip()

    return (
        len(columns) == len(expected_columns)
        and set(columns) == expected_columns
    )


def detect_dataset_type(file_path):
    """Identify the dataset type from its original CSV structure."""

    file_path = Path(file_path)

    is_crop = _matches_schema(
        file_path,
        CROP_SOURCE_COLUMNS,
    )

    is_category = _matches_schema(
        file_path,
        CATEGORY_SOURCE_COLUMNS,
        skiprows=7,
        remove_unnamed=True,
    )

    if is_crop and is_category:
        raise ValueError(
            "Ambiguous dataset structure."
        )

    if is_crop:
        return "crop"

    if is_category:
        return "category"

    raise ValueError(
        "Unsupported dataset structure. "
        "The CSV does not match any supported source format."
    )
