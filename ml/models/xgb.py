import xgboost

from config import CONFIG, model_params
from models.sklearn_common import smote_pipeline
from models.torch_common import accelerator


def negative_to_positive_ratio(y):
    return int((y == 0).sum()) / max(int((y == 1).sum()), 1)


def build_pipeline(y):
    return smote_pipeline(xgboost.XGBClassifier(
        **model_params("xgb"),
        scale_pos_weight=negative_to_positive_ratio(y),
        random_state=CONFIG["random_state"],
        device=accelerator("xgboost"),
    ))
