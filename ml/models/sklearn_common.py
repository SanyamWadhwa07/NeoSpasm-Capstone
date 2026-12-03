from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline as ImbPipeline
from sklearn.preprocessing import StandardScaler

from config import CONFIG


def smote_pipeline(classifier):
    return ImbPipeline([
        ("scaler", StandardScaler()),
        ("smote", SMOTE(random_state=CONFIG["random_state"], **CONFIG["smote"])),
        ("clf", classifier),
    ])
