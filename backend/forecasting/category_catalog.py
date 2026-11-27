# Centralized configuration for category-level demand forecasting.

CATEGORY_CATALOG = {
    "Feed": {
        "dataset_id": "DS001",
        "forecast_code": "FD",
        "aliases": ("feed", "اعلاف", "الأعلاف", "الاعلاف"),
    },
    "Dates": {
        "dataset_id": "DS002",
        "forecast_code": "DT",
        "aliases": ("dates", "تمور", "التمور"),
    },
    "Vegetables": {
        "dataset_id": "DS003",
        "forecast_code": "VG",
        "aliases": ("vegetables", "خضروات", "الخضروات", "الخضراوات"),
    },
    "Fruits": {
        "dataset_id": "DS004",
        "forecast_code": "FR",
        "aliases": ("fruits", "فاكهة", "فاكهه", "فواكه"),
    },
}


# Category name -> DatasetID
CATEGORY_DATASETS = {
    name: info["dataset_id"]
    for name, info in CATEGORY_CATALOG.items()
}


# Category name -> ForecastID prefix
CATEGORY_CODES = {
    name: info["forecast_code"]
    for name, info in CATEGORY_CATALOG.items()
}


# Category alias -> Standard category name
CATEGORY_ALIASES = {
    alias: name
    for name, info in CATEGORY_CATALOG.items()
    for alias in info["aliases"]
}


# ForecastID prefix -> Category name
CATEGORY_NAMES = {
    code: name
    for name, code in CATEGORY_CODES.items()
}