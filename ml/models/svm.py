from sklearn.svm import SVC

from config import CONFIG, model_params
from models.sklearn_common import smote_pipeline


def build_pipeline(y):
    return smote_pipeline(SVC(**model_params("svm"), random_state=CONFIG["random_state"]))
