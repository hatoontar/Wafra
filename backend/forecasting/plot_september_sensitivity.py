from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.dates as mdates

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results_dataset3_sensitivity"
PLOTS = RESULTS / "plots"
PLOTS.mkdir(parents=True, exist_ok=True)

categories = {
    "الاعلاف": "Feed",
    "فاكهه": "Fruits",
    "التمور": "Dates",
    "الخضراوات": "Vegetables",
}

category_order = ["Feed", "Fruits", "Dates", "Vegetables"]

models = [
    "Naive",
    "ARIMA(1,1,1)",
    "Holt",
    "XGBoost",
    "Tuned ARIMA",
]

original = pd.read_csv(
    HERE / "results_dataset3" / "dataset3_forecast_metrics.csv"
)

sensitivity = pd.read_csv(
    RESULTS / "dataset3_forecast_metrics.csv"
)

def prepare(df):
    df = df[
        df["evaluation_strategy"] == "expanding_window"
    ].copy()

    df["Category"] = df["category"].map(categories)

    df.loc[(df["Category"] == "Dates") & (df["model"] == "ARIMA(1,1,1)"), "model"] = "ARIMAX(1,1,1)"

    assert len(df) == 20
    assert df["Category"].notna().all()
    assert not df.duplicated(["Category", "model"]).any()
    assert df["successful_test_months"].eq(3).all()
    assert df["naive_fallback_months"].eq(0).all()

    return df

original = prepare(original)
sensitivity = prepare(sensitivity)

comparison = original.merge(
    sensitivity,
    on=["Category", "model"],
    suffixes=("_included", "_excluded"),
    validate="one_to_one",
)

assert len(comparison) == 20

comparison["Accuracy_change_pp"] = (
    comparison["Accuracy_excluded"]
    - comparison["Accuracy_included"]
)

comparison[
    [
        "Category", "model",
        "Accuracy_included", "Accuracy_excluded",
        "Accuracy_change_pp",
        "MAE_included", "MAE_excluded",
        "RMSE_included", "RMSE_excluded",
        "MAPE_included", "MAPE_excluded",
    ]
].to_csv(
    RESULTS / "september_sensitivity_all_models.csv",
    index=False,
)

included_color = "#4472C4"
excluded_color = "#ED7D31"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.axisbelow": True,
})

# FIGURE 1: Best model accuracy

best_original = original.loc[
    original.groupby("Category")["Accuracy"].idxmax()
].set_index("Category").loc[category_order]

best_sensitivity = sensitivity.loc[
    sensitivity.groupby("Category")["Accuracy"].idxmax()
].set_index("Category").loc[category_order]

summary = pd.DataFrame({
    "Original_model": best_original["model"],
    "Original_accuracy": best_original["Accuracy"],
    "Sensitivity_model": best_sensitivity["model"],
    "Sensitivity_accuracy": best_sensitivity["Accuracy"],
})

summary["Change_pp"] = (
    summary["Sensitivity_accuracy"]
    - summary["Original_accuracy"]
)

summary.to_csv(
    RESULTS / "september_sensitivity_summary.csv"
)

x = np.arange(len(category_order))
width = 0.34

fig, ax = plt.subplots(figsize=(11, 6))

b1 = ax.bar(
    x - width / 2,
    summary["Original_accuracy"],
    width,
    color=included_color,
    label="September 2022 included",
)

b2 = ax.bar(
    x + width / 2,
    summary["Sensitivity_accuracy"],
    width,
    color=excluded_color,
    label="September 2022 excluded",
)

ax.bar_label(b1, fmt="%.2f%%", padding=4)
ax.bar_label(b2, fmt="%.2f%%", padding=4)

ax.set_xticks(x)
ax.set_xticklabels(category_order)
ax.set_ylabel("Forecast accuracy (%)")
ax.set_ylim(0, 110)
ax.set_yticks(np.arange(0, 101, 20))
ax.set_title(
    "Effect of Excluding September 2022\n"
    "Best-Performing Model per Category",
    fontweight="bold",
    pad=15,
)
ax.legend(loc="lower center")
ax.grid(axis="y", alpha=0.2)

fig.text(
    0.5, 0.02,
    "Expanding-window evaluation | "
    "Identical test period: September-November 2023",
    ha="center", fontsize=10,
)

fig.tight_layout(rect=[0, 0.05, 1, 1])

fig.savefig(
    PLOTS / "september_sensitivity_best_model_accuracy.png",
    dpi=300,
    bbox_inches="tight",
)
plt.close(fig)

# FIGURE 2: All five models by category

fig, axes = plt.subplots(
    2, 2, figsize=(15, 10), sharey=True
)

x = np.arange(len(models))

for ax, category in zip(axes.flat, category_order):

    category_models = ["ARIMAX(1,1,1)" if category == "Dates" and m == "ARIMA(1,1,1)" else m for m in models]

    subset = comparison[
        comparison["Category"] == category
    ].set_index("model").loc[category_models]

    b1 = ax.bar(
        x - width / 2,
        subset["Accuracy_included"],
        width,
        color=included_color,
        label="Included",
    )

    b2 = ax.bar(
        x + width / 2,
        subset["Accuracy_excluded"],
        width,
        color=excluded_color,
        label="Excluded",
    )

    ax.bar_label(b1, fmt="%.1f", padding=3, fontsize=8)
    ax.bar_label(b2, fmt="%.1f", padding=3, fontsize=8)

    ax.set_title(category, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(category_models, rotation=20, ha="right")
    ax.set_ylabel("Forecast accuracy (%)")
    ax.set_ylim(0, 110)
    ax.set_yticks(np.arange(0, 101, 20))
    ax.grid(axis="y", alpha=0.2)

fig.suptitle(
    "September 2022 Sensitivity Analysis by Forecasting Model",
    fontsize=16,
    fontweight="bold",
)

handles, labels = axes[0, 0].get_legend_handles_labels()

fig.legend(
    handles, labels,
    loc="upper center",
    bbox_to_anchor=(0.5, 0.94),
    ncol=2,
)

fig.text(
    0.5, 0.015,
    "Expanding-window evaluation | "
    "Test period: September-November 2023",
    ha="center",
    fontsize=10,
)

fig.tight_layout(rect=[0, 0.04, 1, 0.89])

fig.savefig(
    PLOTS / "september_sensitivity_all_models.png",
    dpi=300,
    bbox_inches="tight",
)
plt.close(fig)

# FIGURE 3: Historical monthly quantities

historical = pd.read_csv(
    HERE.parent / "data"
    / "quantities_and_prices_cleaned_for_forecasting.csv"
)

historical["date"] = pd.to_datetime({
    "year": historical["year"],
    "month": historical["month"],
    "day": 1,
})

historical = historical[
    historical["date"].between(
        "2022-09-01", "2023-11-01"
    )
].copy()

historical["Category"] = historical["category"].map(
    categories
)

historical = historical.groupby(
    ["Category", "date"], as_index=False
)["quantity"].sum()

fig, axes = plt.subplots(2, 2, figsize=(14, 9))

for ax, category in zip(axes.flat, category_order):

    subset = historical[
        historical["Category"] == category
    ].sort_values("date")

    assert len(subset) == 15

    september = subset[
        subset["date"] == pd.Timestamp("2022-09-01")
    ]

    ax.plot(
        subset["date"],
        subset["quantity"],
        marker="o",
        markersize=4,
        color=included_color,
        linewidth=1.8,
    )

    ax.scatter(
        september["date"],
        september["quantity"],
        color="#C00000",
        s=90,
        zorder=5,
        label="September 2022",
    )

    ax.annotate(
        f'{september["quantity"].iloc[0]:,.0f}',
        (
            september["date"].iloc[0],
            september["quantity"].iloc[0],
        ),
        xytext=(10, 12),
        textcoords="offset points",
        color="#C00000",
        fontweight="bold",
    )

    ax.set_title(category, fontweight="bold")
    ax.set_ylabel("Quantity (tons)")
    ax.set_ylim(bottom=0)

    ax.xaxis.set_major_locator(
        mdates.MonthLocator(interval=1)
    )
    ax.xaxis.set_major_formatter(
        mdates.DateFormatter("%b %Y")
    )

    ax.tick_params(axis="x", rotation=60, labelsize=8)
    ax.grid(axis="y", alpha=0.2)
    # Individual legend removed

fig.suptitle(
    "Historical Monthly Quantities: September 2022-November 2023",
    fontsize=15,
    fontweight="bold",
)

fig.legend(handles=[axes.flat[0].collections[0]], labels=["September 2022"], loc="upper center", bbox_to_anchor=(0.5, 0.94), frameon=False)
fig.tight_layout(rect=[0, 0, 1, 0.89])

fig.savefig(
    PLOTS / "september_2022_historical_quantities.png",
    dpi=300,
    bbox_inches="tight",
)
plt.close(fig)

print("\nSensitivity comparison:")
print(summary.round(3).to_string())

print("\nGenerated charts:")
for path in sorted(PLOTS.glob("september*.png")):
    print(path.name)

print("\nAll sensitivity charts saved successfully.")

