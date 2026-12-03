import xgboost
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier, StackingClassifier
from sklearn.linear_model import LogisticRegression

from config import CONFIG, model_params
from models.sklearn_common import smote_pipeline
from models.torch_common import accelerator

PARAMS = model_params("stacking")
RANDOM_STATE = CONFIG["random_state"]


def build_pipeline(y):
    estimators = [
        ("rf", smote_pipeline(RandomForestClassifier(**PARAMS["rf"], random_state=RANDOM_STATE))),
        ("xgb", smote_pipeline(xgboost.XGBClassifier(**PARAMS["xgb"], device=accelerator("xgboost"),
                                                     random_state=RANDOM_STATE))),
        ("et", smote_pipeline(ExtraTreesClassifier(**PARAMS["et"], random_state=RANDOM_STATE))),
    ]
    return StackingClassifier(
        estimators=estimators,
        final_estimator=LogisticRegression(**PARAMS["meta_learner"], random_state=RANDOM_STATE),
        **PARAMS["stacking"],
    )
