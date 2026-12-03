# NeoSpasm: Multimodal Detection and Phenotype Analysis of Infantile Spasms Using Edge AI

**Team:** CPG No. 85

- Manika Singla
- Parth Biyani
- Raghav Khurana
- Sanyam Wadhwa
- Vaibhavi Jain

## Directory Structure

```
NeoSpasm-Capstone/
├── app/
│   ├── android/
│   ├── assets/
│   │   └── config/
│   │       └── dashboard.json
│   ├── ios/
│   ├── lib/
│   │   ├── core/
│   │   │   ├── models/
│   │   │   │   ├── event_model.dart
│   │   │   │   ├── monitoring_model.dart
│   │   │   │   ├── notification_model.dart
│   │   │   │   ├── patient_model.dart
│   │   │   │   └── phenotype_model.dart
│   │   │   └── theme/
│   │   │       ├── app_colors.dart
│   │   │       ├── app_text_styles.dart
│   │   │       └── app_theme.dart
│   │   ├── features/
│   │   │   └── dashboard/
│   │   │       ├── data/
│   │   │       │   ├── dashboard_data.dart
│   │   │       │   └── eeg_recording.dart
│   │   │       └── presentation/
│   │   │           ├── widgets/
│   │   │           │   ├── shared/
│   │   │           │   │   ├── ns_card.dart
│   │   │           │   │   ├── ns_chip.dart
│   │   │           │   │   ├── ns_dot.dart
│   │   │           │   │   ├── ns_hair.dart
│   │   │           │   │   └── section_label.dart
│   │   │           │   ├── alert_banner.dart
│   │   │           │   ├── burden_card.dart
│   │   │           │   ├── burden_chart.dart
│   │   │           │   ├── eeg_traces.dart
│   │   │           │   ├── event_spark.dart
│   │   │           │   ├── fusion_bar.dart
│   │   │           │   ├── head_topo.dart
│   │   │           │   ├── history_card.dart
│   │   │           │   ├── iess_severity_card.dart
│   │   │           │   ├── infant_asymmetry.dart
│   │   │           │   ├── live_monitoring_card.dart
│   │   │           │   ├── notifications_card.dart
│   │   │           │   ├── patient_card.dart
│   │   │           │   ├── phenotype_card.dart
│   │   │           │   ├── top_bar.dart
│   │   │           │   └── video_feed.dart
│   │   │           └── dashboard_screen.dart
│   │   └── main.dart
│   ├── linux/
│   ├── macos/
│   ├── test/
│   │   └── dashboard_data_test.dart
│   ├── web/
│   ├── windows/
│   ├── analysis_options.yaml
│   ├── pubspec.lock
│   └── pubspec.yaml
├── cv/
│   ├── common/
│   │   ├── labels.py
│   │   ├── metrics.py
│   │   ├── reporting.py
│   │   ├── runtime.py
│   │   ├── splits.py
│   │   ├── video.py
│   │   └── windows.py
│   ├── pose/
│   │   ├── features.py
│   │   ├── landmarks.py
│   │   ├── models.py
│   │   ├── preprocess.py
│   │   └── train.py
│   ├── r3d18/
│   │   ├── slurm/
│   │   │   └── train.sbatch
│   │   ├── dataset.py
│   │   ├── evaluate.py
│   │   ├── grid_search.py
│   │   ├── model.py
│   │   ├── predict.py
│   │   └── train.py
│   ├── videomae/
│   │   ├── dataset.py
│   │   ├── ensemble.py
│   │   ├── evaluate.py
│   │   ├── frames.py
│   │   ├── model.py
│   │   ├── postprocess.py
│   │   ├── predict.py
│   │   └── train.py
│   ├── config.py
│   ├── config.yaml
│   └── requirements.txt
├── ml/
│   ├── ecg/
│   │   └── ecg.py
│   ├── eeg/
│   │   ├── features.py
│   │   ├── recording.py
│   │   └── windows.py
│   ├── evaluation/
│   │   └── cv.py
│   ├── models/
│   │   ├── bilstm.py
│   │   ├── cnn1d.py
│   │   ├── eegnet.py
│   │   ├── extratrees.py
│   │   ├── lgbm.py
│   │   ├── mlp.py
│   │   ├── moe.py
│   │   ├── registry.py
│   │   ├── rf.py
│   │   ├── sklearn_common.py
│   │   ├── stacking.py
│   │   ├── svm.py
│   │   ├── torch_common.py
│   │   ├── voting.py
│   │   └── xgb.py
│   ├── config.py
│   ├── config.yaml
│   ├── evaluate.py
│   ├── requirements.txt
│   ├── run_all.py
│   └── visualise.py
└── web/
    ├── app/
    │   ├── api/
    │   │   ├── eeg/
    │   │   │   └── route.ts
    │   │   ├── exam/
    │   │   │   └── route.ts
    │   │   ├── patient/
    │   │   │   └── route.ts
    │   │   └── spasms/
    │   │       ├── [id]/
    │   │       │   └── route.ts
    │   │       ├── clusters/
    │   │       │   └── route.ts
    │   │       ├── summary/
    │   │       │   └── route.ts
    │   │       └── route.ts
    │   ├── favicon.ico
    │   ├── globals.css
    │   ├── icon.svg
    │   ├── layout.tsx
    │   └── page.tsx
    ├── components/
    │   ├── views/
    │   │   ├── AlertConfigView.tsx
    │   │   ├── DocsView.tsx
    │   │   ├── EEGReviewView.tsx
    │   │   ├── EventsView.tsx
    │   │   ├── PatientsView.tsx
    │   │   ├── ReportsView.tsx
    │   │   └── TrendsView.tsx
    │   ├── EEGWaveform.tsx
    │   ├── EventsList.tsx
    │   ├── IESSSeverity.tsx
    │   ├── LiveMonitoring.tsx
    │   ├── PatientCard.tsx
    │   ├── PhenotypeAnalysis.tsx
    │   ├── Sidebar.tsx
    │   ├── SpasmAlert.tsx
    │   ├── SpasmBurden.tsx
    │   └── TopBar.tsx
    ├── config/
    │   ├── dashboard.json
    │   └── spasms.json
    ├── lib/
    │   ├── nspack-reader.ts
    │   ├── spasm-data.ts
    │   └── use-spasm-data.ts
    ├── public/
    │   └── montage.png
    ├── types/
    │   └── spasm.ts
    ├── next.config.ts
    ├── package-lock.json
    ├── package.json
    ├── postcss.config.mjs
    └── tsconfig.json
```
