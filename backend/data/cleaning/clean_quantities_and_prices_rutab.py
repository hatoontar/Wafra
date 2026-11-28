import pandas as pd
import numpy as np
from pathlib import Path


# --------------------------------------------------
# File paths
# --------------------------------------------------
DATA_FOLDER = Path(__file__).resolve().parent.parent

DEFAULT_INPUT_FILE = (
    DATA_FOLDER
    / "Quantities and average prices of agricultural products sold 2024.csv"
)

DEFAULT_OUTPUT_FILE = (
    DATA_FOLDER
    / "quantities_and_prices_cleaned_for_forecasting.csv"
)



def clean_dataset(input_file=DEFAULT_INPUT_FILE, output_file=DEFAULT_OUTPUT_FILE, audit_file=None):
    input_file = Path(input_file)
    output_file = Path(output_file)
    # --------------------------------------------------
    # Read the dataset
    # --------------------------------------------------
    df = pd.read_csv(input_file, skiprows=7)


    # --------------------------------------------------
    # Remove empty columns and clean column names
    # --------------------------------------------------
    df = df.loc[
        :,
        ~df.columns.astype(str).str.startswith("Unnamed")
    ]

    df.columns = df.columns.astype(str).str.strip()

    # Accept only the original source schema (column order may vary).
    expected_source_columns = {
        "السنوات", "الأشهر", "المنطقة", "المنتجات",
        "حزم المنتج", "حجم المنتجات", "السعر بالريال",
    }
    if len(df.columns) != len(set(df.columns)) or set(df.columns) != expected_source_columns:
        raise ValueError(
            f"بنية المصدر غير مدعومة. أعمدة ناقصة: {sorted(expected_source_columns - set(df.columns))}؛ "
            f"أعمدة غير متوقعة: {sorted(set(df.columns) - expected_source_columns)}"
        )


    # --------------------------------------------------
    # Remove unnecessary column if present
    # --------------------------------------------------
    if "حزم المنتج" in df.columns:
        df = df.drop(columns="حزم المنتج")


    # --------------------------------------------------
    # Rename Arabic column names to English
    # --------------------------------------------------
    column_mapping = {
        "السنوات": "year",
        "الأشهر": "month",
        "المنتجات": "category",
        "حجم المنتجات": "quantity",
    }

    df = df.rename(columns=column_mapping)


    # --------------------------------------------------
    # Validate required columns
    # --------------------------------------------------
    required_columns = [
        "year",
        "month",
        "category",
        "quantity",
    ]

    missing_columns = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(f"أعمدة ناقصة: {missing_columns}")


    # --------------------------------------------------
    # Clean category names
    # --------------------------------------------------
    df["category"] = (
        df["category"]
        .astype("string")
        .str.strip()
    )


    # --------------------------------------------------
    # Create Rutab dummy variable BEFORE renaming
    # 1 = Rutab
    # 0 = Regular dates and other products
    # --------------------------------------------------
    df["is_rutab"] = (
        df["category"] == "الرطب"
    ).astype(int)


    # --------------------------------------------------
    # Remove excluded categories
    # --------------------------------------------------
    excluded_categories = [
        "عضوي",
        "اللحوم",
        "بيض المائدة",
    ]

    df = df[
        ~df["category"].isin(excluded_categories)
    ].copy()


    # --------------------------------------------------
    # Convert numeric columns
    # --------------------------------------------------
    for column in ["year", "month"]:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    if not np.isfinite(df[["year", "month"]].to_numpy(dtype=float)).all():
        raise ValueError("قيم السنة أو الشهر مفقودة أو غير صالحة.")
    if (df[["year", "month"]] % 1 != 0).any().any():
        raise ValueError("يجب أن تكون السنة والشهر أعدادًا صحيحة.")

    df["year"] = df["year"].astype(int)
    df["month"] = df["month"].astype(int)

    raw_quantity = df["quantity"]
    df["quantity"] = pd.to_numeric(raw_quantity, errors="coerce")
    invalid = raw_quantity.notna() & raw_quantity.astype(str).str.strip().ne("") & df["quantity"].isna()
    if invalid.any() or np.isinf(df["quantity"]).any():
        raise ValueError("قيم الكمية الرقمية غير صالحة.")
    if (df["quantity"].dropna() < 0).any():
        raise ValueError("تم العثور على قيم كمية سالبة.")


    # --------------------------------------------------
    # Validate month values
    # --------------------------------------------------
    if not df["month"].between(1, 12).all():
        raise ValueError("تم العثور على قيم شهر غير صالحة.")


    # --------------------------------------------------
    # Create temporary date column
    # --------------------------------------------------
    df["Date"] = pd.to_datetime(
        dict(
            year=df["year"],
            month=df["month"],
            day=1,
        ),
        errors="coerce",
    )

    if df["Date"].isna().any():
        raise ValueError("تم العثور على تواريخ غير صالحة في مجموعة البيانات.")


    # --------------------------------------------------
    # Rename Rutab to Dates
    # Keep is_rutab to distinguish the two
    # --------------------------------------------------
    df.loc[
        df["is_rutab"] == 1,
        "category"
    ] = "التمور"


    # --------------------------------------------------
    # Validate remaining data
    # --------------------------------------------------
    if df.empty:
        raise ValueError("لم تتبقَّ أي بيانات بعد تطبيق الفلاتر.")

    if df["category"].isna().any():
        raise ValueError("تم العثور على أسماء فئات مفقودة.")


    # --------------------------------------------------
    # Aggregate quantities nationally
    # Keep regular dates and Rutab separate
    # --------------------------------------------------
    group_columns = [
        "year",
        "month",
        "category",
        "is_rutab",
    ]

    df = (
        df.groupby(group_columns, as_index=False)
        .agg(quantity=("quantity", lambda values: values.sum(skipna=False)))
    )


    # --------------------------------------------------
    # Validate missing category-months BEFORE any trimming
    # or imputation. A partial total with a blank source
    # quantity is treated as missing, not as a known total.
    # --------------------------------------------------
    MISSING_THRESHOLD = 5.0
    categories = ["الاعلاف", "التمور", "الخضراوات", "فاكهه"]
    if not set(df["category"]).issubset(categories):
        raise ValueError("فئة تنبؤ غير متوقعة.")

    df["Date"] = pd.to_datetime(dict(year=df["year"], month=df["month"], day=1))
    months = pd.date_range(df["Date"].min(), df["Date"].max(), freq="MS")
    expected = pd.MultiIndex.from_product([months, categories], names=["Date", "category"])
    monthly = df.groupby(["Date", "category"])["quantity"].agg(
        lambda values: values.sum(skipna=False)
    ).reindex(expected)
    missing = monthly.isna()
    missing_percentage = 100 * missing.sum() / len(expected)
    print(f"Expected observations: {len(expected)}")
    print(f"Missing observations: {missing.sum()}")
    print(f"Missing percentage before cleaning: {missing_percentage:.2f}%")
    for category in categories:
        print(f"{category}: {100 * missing.xs(category, level='category').mean():.2f}% missing")
    if missing_percentage >= MISSING_THRESHOLD:
        raise ValueError("تم الوصول إلى حد القيم المفقودة المسموح به أو تجاوزه.")

    # Trim leading months until all categories have an actual observation.
    complete = monthly.unstack("category").notna().all(axis=1)
    if not complete.any():
        raise ValueError("لا يوجد شهر بداية مكتمل البيانات.")
    start = complete[complete].index[0]
    trimmed = months[months < start]
    print("Trimmed starting months:", [str(m.date()) for m in trimmed])

    # Flag imputed category-months. For an imputed
    # category-month, copy the last actual component rows,
    # including the Rutab split, rather than inventing a split.
    # Record provenance separately for downstream evaluation.
    rows = []
    audit = []
    last_actual = {}
    for month in months[months >= start]:
        for category in categories:
            current = df[(df["Date"] == month) & (df["category"] == category)].copy()
            if missing.loc[(month, category)]:
                source_month, source_rows = last_actual[category]
                current = source_rows.copy()
                current["Date"] = month
                current["year"] = month.year
                current["month"] = month.month
                current["is_imputed"] = 1
                audit.append({"date": month.date(), "category": category,
                              "action": "forward_fill", "source_date": source_month.date()})
            else:
                current["is_imputed"] = 0
                last_actual[category] = (month, current.copy())
            rows.append(current)
    for month in trimmed:
        for category in categories:
            audit.append({"date": month.date(), "category": category,
                          "action": "trimmed", "source_date": ""})
    df = pd.concat(rows, ignore_index=True)
    audit_file = output_file.with_name("quantities_and_prices_missing_audit.csv") if audit_file is None else Path(audit_file)
    pd.DataFrame(audit, columns=["date", "category", "action", "source_date"]).to_csv(
        audit_file, index=False, encoding="utf-8-sig"
    )
    print("Historical period:", start.date(), "to", months[-1].date())
    print("Months per category:", len(months[months >= start]))
    print("Imputed observations:", sum(row["action"] == "forward_fill" for row in audit))
    print("Missing-value audit:", audit_file)


    # --------------------------------------------------
    # Sort records
    # --------------------------------------------------
    df = df.sort_values(
        ["category", "is_rutab", "year", "month"]
    ).reset_index(drop=True)


    # --------------------------------------------------
    # Arrange final columns
    # --------------------------------------------------
    df = df[
        [
            "year",
            "month",
            "category",
            "quantity",
            "is_rutab",
            "is_imputed",
        ]
    ]


    # --------------------------------------------------
    # Save cleaned dataset
    # --------------------------------------------------
    df.to_csv(
        output_file,
        index=False,
        encoding="utf-8-sig",
    )


    # --------------------------------------------------
    # Summary
    # --------------------------------------------------
    print("Cleaned Dataset 3 saved successfully.")
    print("Rows:", len(df))
    print("Categories:", df["category"].unique().tolist())
    print("Columns:", df.columns.tolist())
    print("Rutab rows:", int(df["is_rutab"].sum()))
    print("Regular dates and other rows:", int((df["is_rutab"] == 0).sum()))
    print(
        "Duplicate records after aggregation:",
        df.duplicated(subset=group_columns).sum()
    )
    print("Saved to:", output_file)
    return df


if __name__ == "__main__":
    clean_dataset()
