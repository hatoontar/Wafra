import logging
from pathlib import Path
from threading import Lock

from django.core.management import call_command
from django.db import transaction

from data.cleaning.clean_crop_requests import clean_dataset
from .evaluate_selected_crop_models import evaluate
from .forecast_future_crop_requests import main as generate_forecasts
from .forecast_additional_crop_requests import main as generate_additional_forecasts


logger = logging.getLogger(__name__)

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE.parent / "data"

CLEANED_FILE = DATA_DIR / "crop_requests_cleaned.csv"
GROUPED_FILE = DATA_DIR / "crop_requests_grouped.csv"
LEAFY_AUDIT_FILE = DATA_DIR / "crop_requests_leafy_audit.csv"
MISSING_AUDIT_FILE = DATA_DIR / "crop_requests_missing_audit.csv"
NEW_CROPS_FILE = DATA_DIR / "crop_requests_new_crops.csv"

EVALUATION_DIR = HERE / "application_evaluation_dataset2"

SELECTION_FILE = (
    HERE / "model_comparison_dataset2_grouped"
    / "selected_model_by_crop.csv"
)

RMSE_FILE = EVALUATION_DIR / "selected_model_rmse_by_crop.csv"
REVIEW_FILE = EVALUATION_DIR / "new_crop_evaluation_review.csv"

PIPELINE_LOCK = Lock()


def run_crop_pipeline(uploaded_file_path, admin_email):

    uploaded_file_path = Path(uploaded_file_path)

    with PIPELINE_LOCK:

        stage = "validation"

        try:
            # 1. Validate and clean the uploaded dataset.
            clean_dataset(
                input_file=uploaded_file_path,
                output_file=CLEANED_FILE,
                grouped_file=GROUPED_FILE,
                leafy_audit_file=LEAFY_AUDIT_FILE,
                missing_audit_file=MISSING_AUDIT_FILE,
                new_crops_file=NEW_CROPS_FILE,
            )

            # 2. Reevaluate the selected models.
            stage = "evaluation"

            evaluate(
                input_file=GROUPED_FILE,
                selection_file=SELECTION_FILE,
                audit_file=MISSING_AUDIT_FILE,
                new_crops_file=NEW_CROPS_FILE,
                output_dir=EVALUATION_DIR,
            )

            # 3. Generate forecasts.
            stage = "forecasting"

            generate_forecasts(
                input_file=GROUPED_FILE,
                selection_file=SELECTION_FILE,
                rmse_file=RMSE_FILE,
            )

            generate_additional_forecasts(
                input_file=NEW_CROPS_FILE,
                review_file=REVIEW_FILE,
                supported_file=GROUPED_FILE,
            )

            # 4. Store historical records and forecasts.
            stage = "database_storage"

            with transaction.atomic():

                call_command(
                    "load_crop_requests",
                    str(GROUPED_FILE),
                    admin_email=admin_email,
                )

                call_command("load_crop_forecasts")

            logger.info(
                "Crop forecasting pipeline completed successfully."
            )

            return {
                "success": True,
                "dataset_type": "crop",
                "message": "Crop forecasts updated successfully.",
            }

        except Exception as exc:

            logger.exception(
                "Crop forecasting pipeline failed at stage: %s",
                stage,
            )

            return {
                "success": False,
                "dataset_type": "crop",
                "stage": stage,
                "message": str(exc),
            }