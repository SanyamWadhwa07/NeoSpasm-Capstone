from sklearn.ensemble import RandomForestClassifier

from config import CONFIG, model_params
from models.sklearn_common import smote_pipeline


def build_pipeline(y):
    return smote_pipeline(RandomForestClassifier(**model_params("rf"), random_state=CONFIG["random_state"]))
