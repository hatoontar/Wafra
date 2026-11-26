
import logging
from pathlib import Path
from threading import Lock

from django.core.management import call_command
from django.db import transaction

from data.cleaning.clean_quantities_and_prices_rutab import clean_dataset
from .evaluate_selected_category_models import evaluate
from .forecast_future_quantities_and_prices import main as generate_forecasts


logger = logging.getLogger(__name__)

HERE = Path(__file__).resolve().parent

CLEANED_FILE = (
    HERE.parent
    / "data"
    / "quantities_and_prices_cleaned_for_forecasting.csv"
)

EVALUATION_DIR = HERE / "application_evaluation_dataset3"

FORECAST_DIR = HERE / "future_forecasts_dataset3"

RMSE_FILE = (
    EVALUATION_DIR
    / "dataset3_rolling_origin_horizon_metrics.csv"
)

PIPELINE_LOCK = Lock()


def run_category_pipeline(uploaded_file_path, admin_email):
    uploaded_file_path = Path(uploaded_file_path)

    with PIPELINE_LOCK:

        stage = "validation"

        try:
            # 1. Validate and preprocess the uploaded dataset.
            clean_dataset(
                input_file=uploaded_file_path,
                output_file=CLEANED_FILE,
            )

            # 2. Reevaluate the previously selected models.
            stage = "evaluation"

            evaluate(
                input_file=CLEANED_FILE,
                output_dir=EVALUATION_DIR,
            )

            # 3. Generate the next three monthly forecasts.
            stage = "forecasting"

            generate_forecasts(
                input_file=CLEANED_FILE,
                rmse_file=RMSE_FILE,
                output_dir=FORECAST_DIR,
            )

            # 4. Store historical data and forecasts together.
            stage = "database_storage"

            with transaction.atomic():

                call_command(
                    "load_quantities_and_prices",
                    admin_email=admin_email,
                    csv_path=str(CLEANED_FILE),
                )

                call_command("load_category_forecasts")

                # 5. Regenerate harvest recommendations from the stored forecasts.
                stage = "harvest_recommendations"
                call_command("generate_harvest_recommendations")

            logger.info(
                "Category forecasting pipeline completed successfully."
            )

            return {
                "success": True,
                "dataset_type": "category",
                "message": "Category forecasts updated successfully.",
            }

        except Exception as exc:

            logger.exception(
                "Category pipeline failed during %s.",
                stage,
            )

            return {
                "success": False,
                "dataset_type": "category",
                "stage": stage,
                "message": str(exc),
            }
