import random

from sklearn.model_selection import train_test_split


def patient_of(video, same_patient):
    return same_patient.get(video, video)


def patient_folds(event_counts, n_folds, seed):
    if n_folds == "loso":
        return {patient: index for index, patient in enumerate(sorted(event_counts))}
    positive = sorted((p for p, n in event_counts.items() if n > 0), key=lambda p: (-event_counts[p], p))
    negative = sorted(p for p, n in event_counts.items() if n == 0)
    random.Random(seed).shuffle(negative)
    snake = list(range(n_folds)) + list(range(n_folds))[::-1]
    fold_of = {patient: snake[index % len(snake)] for index, patient in enumerate(positive)}
    fold_of.update({patient: index % n_folds for index, patient in enumerate(negative)})
    return fold_of


def stratified_patient_split(video_is_positive, same_patient, val_frac, test_frac, seed):
    patient_positive = {}
    for video, positive in video_is_positive.items():
        patient = patient_of(video, same_patient)
        patient_positive[patient] = patient_positive.get(patient, False) or bool(positive)
    patients = sorted(patient_positive)
    labels = [int(patient_positive[p]) for p in patients]
    held_frac = val_frac + test_frac
    train_patients, held_patients, _, held_labels = train_test_split(
        patients, labels, test_size=held_frac, random_state=seed, stratify=labels)
    val_patients, test_patients = train_test_split(
        held_patients, test_size=test_frac / held_frac, random_state=seed, stratify=held_labels)
    assignment = {p: "train" for p in train_patients}
    assignment.update({p: "val" for p in val_patients})
    assignment.update({p: "test" for p in test_patients})
    return {video: assignment[patient_of(video, same_patient)] for video in video_is_positive}


def explicit_patient_split(videos, test_videos, val_videos, same_patient):
    missing = sorted(set(test_videos + val_videos) - set(videos))
    if missing:
        raise ValueError(f"split videos without data: {missing}")
    test_patients = {patient_of(v, same_patient) for v in test_videos}
    val_patients = {patient_of(v, same_patient) for v in val_videos}
    if test_patients & val_patients:
        raise ValueError(f"patients in both test and validation: {sorted(test_patients & val_patients)}")
    assignment = {}
    for video in videos:
        patient = patient_of(video, same_patient)
        assignment[video] = "test" if patient in test_patients else "val" if patient in val_patients else "train"
    return assignment
