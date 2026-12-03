from sklearn.ensemble import ExtraTreesClassifier

from config import CONFIG, model_params
from models.sklearn_common import smote_pipeline


def build_pipeline(y):
    return smote_pipeline(ExtraTreesClassifier(**model_params("extratrees"), random_state=CONFIG["random_state"]))
