import lightgbm

from config import CONFIG, model_params
from models.sklearn_common import smote_pipeline
from models.torch_common import accelerator


def build_pipeline(y):
    return smote_pipeline(lightgbm.LGBMClassifier(
        **model_params("lgbm"),
        device=accelerator("lightgbm"),
        random_state=CONFIG["random_state"],
    ))
