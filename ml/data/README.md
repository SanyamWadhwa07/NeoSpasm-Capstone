# Data Directory

Signal modalities are kept in separate trees so each can be regenerated,
inspected, or extended without disturbing the others.

```
data/
├── eeg/
│   ├── raw/     eeg.nspack             source archive (see note below)
│   │            spasms time stamp.xlsx  23 clinician-annotated spasm intervals
│   └── cache/   .cache_features.npz     1672 × 381  combined feature matrix
│                .cache_raw.npz          1672 × 11 × 200  raw EEG windows (µV)
├── ecg/
│   └── cache/   .cache_ecg.npz          1672 × 7 cardiac features,
│                                        + per-sample HR series + R-peak indices
├── emg/         (empty — see below)
└── other/       reserved for future modalities
```

## Important: one source file, two modalities

`eeg.nspack` is a ZIP archive containing **everything** — EEG curves, the ECG
lead, two synchronized video streams, audio, and the Neurosoft metadata. The ECG
is curve 37 *inside that same file*.

That is why `data/ecg/raw/` is empty by design: there is no separate ECG source
file to put there. Only the **derived** ECG products are cached under `data/ecg/`.

## Why EEG and ECG are separated

They need genuinely different processing:

| | EEG | ECG |
|---|---|---|
| Module | `src/preprocessing.py` | `src/ecg_processing.py` |
| Filter | 1–48 Hz + 50 Hz notch | 5–35 Hz (QRS band) + 50 Hz notch |
| Referencing | Common average over 9 scalp electrodes | none (single lead) |
| Time scale | 1-second windows | ±5 s / ±15 s context for rate and variability |
| Cache | `data/eeg/cache/` | `data/ecg/cache/` |

The two feature blocks are built on an identical window grid and concatenated
column-wise into the 381-column matrix, with a shape assertion so they cannot
drift apart silently.

## `emg/` is intentionally empty

EMG `[E1]` **is enabled** in the recording's montage — you can see the channel in
the Neurosoft software — but **no samples were captured**. Its curve is all
`0x00` bytes and the row is flat in the clinical display.

Do not re-investigate this; it is settled. If a re-export with real EMG ever
arrives, drop it here — the EEG+EMG fusion architecture is the natural next step,
since EMG captures the motor manifestation of a spasm independently of the
artifact it creates in the EEG.

## Regenerating caches

Caches are rebuilt automatically when missing. To force a rebuild:

```bash
rm -f data/eeg/cache/*.npz data/ecg/cache/*.npz
python src/run_all_models.py          # rebuilds both, then trains
python src/ecg_processing.py          # ECG only — prints HR summary
```

Feature extraction over the full recording takes several minutes; the caches
exist so repeat runs skip it.

## Provenance / caution

See [`../docs/reports/signal_inventory.md`](../docs/reports/signal_inventory.md)
for the authoritative channel map, the evidence behind it, and the known
signal-quality issues. In particular: two electrodes (C4, CZ) are dead and
excluded, and the channel names in earlier versions of this project were wrong.
