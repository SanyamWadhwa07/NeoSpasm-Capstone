AMBIGUOUS = -1


def window_starts(n_frames, window_frames, stride_frames):
    starts = list(range(0, max(n_frames - window_frames, 0) + 1, stride_frames))
    if n_frames > window_frames and starts[-1] != n_frames - window_frames:
        starts.append(n_frames - window_frames)
    return starts


def interval_overlap(start_a, end_a, start_b, end_b):
    return max(0.0, min(end_a, end_b) - max(start_a, start_b))


def time_overlap_fraction(start, end, events):
    return min(1.0, sum(interval_overlap(start, end, a, b) for a, b in events) / (end - start))


def label_window(fraction, window_cfg):
    rule = window_cfg["label_rule"]
    if rule == "any_overlap":
        return int(fraction > 0)
    if rule != "fraction":
        raise ValueError(f"unknown label_rule: {rule}")
    if fraction >= window_cfg["positive_overlap"]:
        return 1
    if fraction > 0 and window_cfg["exclude_ambiguous"]:
        return AMBIGUOUS
    return 0
