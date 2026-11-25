# Central crop catalog for Wafra.
# Single source of truth for forecasting and produce options.

from .category_catalog import CATEGORY_CODES as FORECAST_CATEGORY_CODES

# Format: (grouped crop name, dataset ID, forecast code)
CROP_CATALOG = (
    ("باذنجان", "CD001", "EGGPL"),
    ("بصل احمر", "CD002", "REDON"),
    ("بصل اخضر", "CD003", "GRNON"),
    ("بطاطس", "CD004", "POT"),
    ("بطيخ", "CD005", "WATERM"),
    ("تمر", "CD006", "DATE"),
    ("تين", "CD007", "FIG"),
    ("ثوم", "CD008", "GARLIC"),
    ("جزر", "CD009", "CARROT"),
    ("خيار", "CD010", "CUC"),
    ("ذرة", "CD011", "CORN"),
    ("رمان", "CD012", "POMEG"),
    ("شمام", "CD013", "MELON"),
    ("شمندر", "CD014", "BEET"),
    ("طماطم", "CD015", "TOM"),
    ("قمح", "CD016", "WHEAT"),
    ("كوسه", "CD017", "ZUC"),
    ("ليمون اخضر", "CD018", "LIME"),
    ("ورقيات", "CD019", "LEAF"),
)


# Generate forecasting mappings from the catalog.

CROP_DATASETS = {
    name: dataset_id
    for name, dataset_id, code in CROP_CATALOG
}

CROP_CODES = {
    name: code
    for name, dataset_id, code in CROP_CATALOG
}

CROP_NAMES = {
    code: name
    for name, dataset_id, code in CROP_CATALOG
}


# Supported produce options by marketplace category.
# Format: (forecast code, registered produce name)
# None means use the original grouped crop name.

PRODUCE_CATALOG = {
    "Vegetables": (
        ("TOM", None),
        ("CUC", None),
        ("EGGPL", None),
        ("POT", None),
        ("CARROT", None),
        ("GARLIC", None),
        ("BEET", None),
        ("REDON", "بصل أحمر"),
        ("ZUC", "كوسة"),
        ("GRNON", "بصل أخضر"),
    ),

    "Fruits": (
        ("FIG", None),
        ("POMEG", None),
        ("MELON", None),
        ("LIME", "ليمون أخضر"),
        ("WATERM", None),
    ),

    "Dates": (
        ("DATE", "سكري"),
        ("DATE", "خلاص"),
        ("DATE", "عجوة"),
        ("DATE", "صقعي"),
        ("DATE", "مجدول"),
    ),

    "Leafy Greens": (
        ("LEAF", "خس"),
        ("LEAF", "نعناع"),
        ("LEAF", "كراث"),
        ("LEAF", "ملوخية"),
        ("LEAF", "بقدونس"),
        ("LEAF", "جرجير"),
    ),

    "Grains and Legumes": (
        ("CORN", None),
        ("WHEAT", None),
    ),
}


# Generate supported produce options and categories.

PRODUCE_OPTIONS = [
    {
        "produce_name": name or CROP_NAMES[code],
        "category": category,
    }
    for category, crops in PRODUCE_CATALOG.items()
    for code, name in crops
]


# Registered produce name -> forecast code

PRODUCE_CROP_CODES = {
    name or CROP_NAMES[code]: code
    for crops in PRODUCE_CATALOG.values()
    for code, name in crops
}


# Registered produce name -> marketplace category

PRODUCE_CATEGORIES = {
    item["produce_name"]: item["category"]
    for item in PRODUCE_OPTIONS
}


# Marketplace categories mapped to existing category-level forecasts.
# Leafy Greens are included in Vegetables forecasts.
# Grains and Legumes have no category-level forecast.
# Feed is forecast-only and cannot be registered as produce.

CATEGORY_CODES = {
    "Vegetables": FORECAST_CATEGORY_CODES["Vegetables"],
    "Fruits": FORECAST_CATEGORY_CODES["Fruits"],
    "Dates": FORECAST_CATEGORY_CODES["Dates"],
    "Leafy Greens": FORECAST_CATEGORY_CODES["Vegetables"],
}