import lightgbm
import xgboost
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from config import CONFIG, model_params
from models.sklearn_common import smote_pipeline
from models.torch_common import accelerator

PARAMS = model_params("voting")
RANDOM_STATE = CONFIG["random_state"]


def build_pipeline(y):
    estimators = [
        ("rf", smote_pipeline(RandomForestClassifier(**PARAMS["rf"], random_state=RANDOM_STATE))),
        ("xgb", smote_pipeline(xgboost.XGBClassifier(**PARAMS["xgb"], device=accelerator("xgboost"),
                                                     random_state=RANDOM_STATE))),
        ("lgb", smote_pipeline(lightgbm.LGBMClassifier(**PARAMS["lgb"], device=accelerator("lightgbm"),
                                                       random_state=RANDOM_STATE))),
        ("svm", smote_pipeline(SVC(**PARAMS["svm"], random_state=RANDOM_STATE))),
    ]
    return Pipeline([
        ("scaler", StandardScaler()),
        ("vote", VotingClassifier(estimators=estimators, **PARAMS["voting"])),
    ])
