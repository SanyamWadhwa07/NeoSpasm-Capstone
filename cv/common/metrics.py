import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve

from common.windows import interval_overlap


def has_both_classes(labels):
    return len(np.unique(labels)) == 2


def window_auc(labels, scores):
    return float(roc_auc_score(labels, scores)) if has_both_classes(labels) else float("nan")


def window_pr_auc(labels, scores):
    return float(average_precision_score(labels, scores)) if has_both_classes(labels) else float("nan")


def roc_points(labels, scores):
    return roc_curve(labels, scores, drop_intermediate=False)


def specificity_at_sensitivity(labels, scores, target):
    if not has_both_classes(labels):
        return float("nan"), float("nan")
    fpr, tpr, thresholds = roc_points(labels, scores)
    index = int(np.argmax(tpr >= target))
    return float(1 - fpr[index]), float(thresholds[index])


def threshold_metrics(labels, scores, threshold):
    predicted = scores >= threshold
    tp, fp = int((predicted & (labels == 1)).sum()), int((predicted & (labels == 0)).sum())
    fn, tn = int((~predicted & (labels == 1)).sum()), int((~predicted & (labels == 0)).sum())

    def ratio(numerator, denominator):
        return numerator / denominator if denominator else float("nan")

    sensitivity, precision = ratio(tp, tp + fn), ratio(tp, tp + fp)
    return {"threshold": float(threshold), "sensitivity": sensitivity, "specificity": ratio(tn, tn + fp),
            "precision": precision, "f1": ratio(2 * precision * sensitivity, precision + sensitivity),
            "accuracy": ratio(tp + tn, len(labels)), "tp": tp, "fp": fp, "fn": fn, "tn": tn}


def window_bce(labels, probabilities, eps):
    clipped = np.clip(probabilities, eps, 1 - eps)
    return -(labels * np.log(clipped) + (1 - labels) * np.log(1 - clipped))


def patient_bootstrap_auc(labels, scores, patients, n_boot, percentiles, seed):
    rng = np.random.default_rng(seed)
    by_patient = {}
    for patient in np.unique(patients):
        mask = patients == patient
        by_patient[patient] = (labels[mask], scores[mask])
    names = list(by_patient)
    samples = []
    for _ in range(n_boot):
        pick = rng.choice(len(names), len(names))
        sample_labels = np.concatenate([by_patient[names[i]][0] for i in pick])
        sample_scores = np.concatenate([by_patient[names[i]][1] for i in pick])
        if has_both_classes(sample_labels):
            samples.append(roc_auc_score(sample_labels, sample_scores))
    if not samples:
        return [float("nan"), float("nan")]
    return [float(v) for v in np.percentile(samples, percentiles)]


def window_summary(table, bootstrap_cfg, seed):
    labelled = table[table.label >= 0]
    labels, scores = labelled.label.to_numpy(), labelled.prob.to_numpy()
    per_patient = [window_auc(g.label.to_numpy(), g.prob.to_numpy())
                   for _, g in labelled.groupby("patient") if has_both_classes(g.label)]
    return {"window_auc": window_auc(labels, scores),
            "window_auc_ci": patient_bootstrap_auc(labels, scores, labelled.patient.to_numpy(),
                                                   bootstrap_cfg["n"], bootstrap_cfg["percentiles"], seed),
            "per_patient_auc_mean": float(np.mean(per_patient)) if per_patient else float("nan"),
            "per_patient_auc_median": float(np.median(per_patient)) if per_patient else float("nan"),
            "window_pr_auc": window_pr_auc(labels, scores)}


def events_near(a, b, tolerance):
    return a[0] <= b[1] + tolerance and a[1] >= b[0] - tolerance


def match_events(truth, predicted, tolerance):
    detected = sum(any(events_near(g, p, tolerance) for p in predicted) for g in truth)
    false_alarms = sum(not any(events_near(p, g, tolerance) for g in truth) for p in predicted)
    return detected, false_alarms


def time_on_spasm(truth, predicted, tolerance):
    zones = []
    for start, end in truth:
        if zones and start - tolerance <= zones[-1][1]:
            zones[-1][1] = end + tolerance
        else:
            zones.append([start - tolerance, end + tolerance])
    return sum(interval_overlap(p0, p1, z0, z1) for p0, p1 in predicted for z0, z1 in zones)


def event_summary(truth_by_video, predicted_by_video, total_seconds, tolerance):
    detected = false_alarms = n_truth = n_predicted = 0
    predicted_seconds = hit_seconds = 0.0
    per_video = {}
    for video, predicted in predicted_by_video.items():
        truth = truth_by_video[video]
        video_detected, video_false_alarms = match_events(truth, predicted, tolerance)
        per_video[video] = (video_detected, video_false_alarms)
        detected += video_detected
        false_alarms += video_false_alarms
        n_truth += len(truth)
        n_predicted += len(predicted)
        predicted_seconds += sum(end - start for start, end in predicted)
        hit_seconds += time_on_spasm(truth, predicted, tolerance)
    hours = total_seconds / 3600
    summary = {"sensitivity": detected / max(n_truth, 1), "detected": detected, "spasms": n_truth,
               "false_alarms": false_alarms, "fa_per_hour": false_alarms / hours,
               "precision": (n_predicted - false_alarms) / max(n_predicted, 1),
               "time_precision": hit_seconds / predicted_seconds if predicted_seconds else float("nan")}
    return summary, per_video
