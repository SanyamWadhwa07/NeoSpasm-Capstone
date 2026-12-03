from sklearn.neural_network import MLPClassifier

from config import CONFIG, model_params
from models.sklearn_common import smote_pipeline


def build_pipeline(y):
    return smote_pipeline(MLPClassifier(**model_params("mlp"), random_state=CONFIG["random_state"]))
