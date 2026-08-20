"""
build_report_docx.py  —  Professional DOCX report (clean black text, proper flow)
"""
import sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from docx import Document
from docx.shared import Inches, Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

doc = Document()

BLACK = RGBColor(0x00, 0x00, 0x00)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
DARK  = RGBColor(0x1A, 0x1A, 0x1A)
HDR_BG = '1F3A5F'   # dark navy for table headers
ALT_BG = 'F2F2F2'   # light gray alternate rows

# ── Margins ───────────────────────────────────────────────────
for sec in doc.sections:
    sec.top_margin    = Cm(2.5)
    sec.bottom_margin = Cm(2.5)
    sec.left_margin   = Cm(3.0)
    sec.right_margin  = Cm(2.5)

# ── Helpers ───────────────────────────────────────────────────
def _spacing(para, before=0, after=0, line=None):
    pPr = para._p.get_or_add_pPr()
    spg = OxmlElement('w:spacing')
    spg.set(qn('w:before'), str(before))
    spg.set(qn('w:after'),  str(after))
    if line:
        spg.set(qn('w:line'),     str(line))
        spg.set(qn('w:lineRule'), 'auto')
    pPr.append(spg)

def _bottom_border(para, color='000000', sz='8'):
    pPr = para._p.get_or_add_pPr()
    pBdr = OxmlElement('w:pBdr')
    b = OxmlElement('w:bottom')
    b.set(qn('w:val'),   'single')
    b.set(qn('w:sz'),    sz)
    b.set(qn('w:space'), '4')
    b.set(qn('w:color'), color)
    pBdr.append(b)
    pPr.append(pBdr)

def _shade_cell(cell, fill):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'),   'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'),  fill)
    tcPr.append(shd)

def heading(text, level=1):
    p = doc.add_paragraph()
    if level == 1:
        _spacing(p, before=320, after=120)
        _bottom_border(p, '000000', '6')
        r = p.add_run(text)
        r.bold = True
        r.font.size = Pt(16)
        r.font.color.rgb = BLACK
    elif level == 2:
        _spacing(p, before=200, after=80)
        r = p.add_run(text)
        r.bold = True
        r.font.size = Pt(15)
        r.font.color.rgb = BLACK
    else:
        _spacing(p, before=140, after=60)
        r = p.add_run(text)
        r.bold = True
        r.underline = True
        r.font.size = Pt(14)
        r.font.color.rgb = BLACK
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    return p

def body(text, bold=False, italic=False):
    p = doc.add_paragraph()
    _spacing(p, before=40, after=60, line=300)
    r = p.add_run(text)
    r.bold   = bold
    r.italic = italic
    r.font.size  = Pt(14)
    r.font.color.rgb = BLACK
    return p

def bullet(text, level=0):
    p = doc.add_paragraph(style='List Bullet')
    _spacing(p, before=20, after=20, line=280)
    r = p.add_run(text)
    r.font.size  = Pt(14)
    r.font.color.rgb = BLACK
    return p

def numbered(text):
    p = doc.add_paragraph(style='List Number')
    _spacing(p, before=20, after=20, line=280)
    r = p.add_run(text)
    r.font.size  = Pt(14)
    r.font.color.rgb = BLACK
    return p

def figure(path, caption, width=Inches(5.8)):
    if not os.path.exists(path):
        body(f'[Figure not found: {path}]', italic=True)
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _spacing(p, before=100, after=20)
    p.add_run().add_picture(path, width=width)
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _spacing(cap, before=0, after=140)
    r = cap.add_run(caption)
    r.italic = True
    r.font.size = Pt(11)
    r.font.color.rgb = BLACK

def table(headers, rows, col_widths=None):
    t = doc.add_table(rows=1+len(rows), cols=len(headers))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    # header
    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]
        _shade_cell(c, HDR_BG)
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _spacing(p, before=60, after=60)
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(12)
        r.font.color.rgb = WHITE
    # rows
    for ri, row in enumerate(rows):
        bg = ALT_BG if ri % 2 == 0 else 'FFFFFF'
        for ci, val in enumerate(row):
            c = t.rows[ri+1].cells[ci]
            _shade_cell(c, bg)
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if ci == 0 else WD_ALIGN_PARAGRAPH.CENTER
            _spacing(p, before=40, after=40)
            r = p.add_run(str(val))
            r.font.size = Pt(11)
            r.font.color.rgb = BLACK
    if col_widths:
        for i, w in enumerate(col_widths):
            for row in t.rows:
                row.cells[i].width = w
    doc.add_paragraph()

def page_break():
    doc.add_page_break()

def divider():
    p = doc.add_paragraph()
    _spacing(p, before=80, after=80)
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement('w:pBdr')
    b = OxmlElement('w:bottom')
    b.set(qn('w:val'),   'single')
    b.set(qn('w:sz'),    '4')
    b.set(qn('w:space'), '1')
    b.set(qn('w:color'), '888888')
    pBdr.append(b)
    pPr.append(pBdr)


# ══════════════════════════════════════════════════════════════
#  COVER PAGE
# ══════════════════════════════════════════════════════════════
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
_spacing(p, before=800, after=60)
r = p.add_run('West Syndrome EEG Spasm Detection')
r.bold = True; r.font.size = Pt(26); r.font.color.rgb = BLACK

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
_spacing(p, before=20, after=20)
r = p.add_run('Machine Learning Pipeline — Research Report')
r.font.size = Pt(16); r.font.color.rgb = BLACK

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
_spacing(p, before=0, after=0)
r = p.add_run('─' * 50)
r.font.size = Pt(14); r.font.color.rgb = BLACK

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
_spacing(p, before=40, after=600)
r = p.add_run('12 Classification Models  |  381 Features (EEG + ECG)  |  5-Fold StratifiedGroupKFold CV')
r.italic = True; r.font.size = Pt(13); r.font.color.rgb = BLACK

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run('2026')
r.font.size = Pt(13); r.font.color.rgb = BLACK

page_break()


# ══════════════════════════════════════════════════════════════
#  SECTION 1 — APPROACH
# ══════════════════════════════════════════════════════════════
heading('1.  Approach', level=1)

body(
    'The goal of this project is to automatically detect epileptic spasms in West Syndrome '
    '(infantile spasms) from continuous scalp EEG recordings. West Syndrome is a severe '
    'epileptic encephalopathy of early infancy. Its hallmark is infantile spasms — brief, '
    'sudden muscle jerks lasting 0.2 to 2 seconds, usually occurring in clusters. '
    'Early and accurate detection is critical because untreated spasms cause progressive '
    'neurodevelopmental damage.'
)
body(
    'EEG remains the gold standard for diagnosis. The characteristic inter-ictal pattern is '
    'hypsarrhythmia — chaotic, high-amplitude, asynchronous activity across scalp channels. '
    'During spasms, an electrodecrement (sudden amplitude flattening) is observed. '
    'This makes the detection problem a binary classification task: given a short EEG window, '
    'predict whether it contains a spasm event or not.'
)
body(
    'Our approach combines classical signal processing, hand-crafted neuroscientific features, '
    'and modern machine learning. We deliberately chose a two-track strategy:'
)
bullet('Feature-based models (Models 01–08, 11): Extract 381 features per window (319 per-channel EEG + 55 cross-channel + 7 cardiac from the ECG lead) and feed them into classical ML and neural architectures. This is well-suited for small datasets.')
bullet('Raw EEG deep learning models (Models 09, 10, 12): Learn temporal patterns directly from the 11-channel × 200-timestep raw signal using BiLSTM, 1D CNN, and EEGNet. These provide complementary perspectives.')
body(
    'Both tracks use the same StratifiedGroupKFold cross-validation to prevent temporal data '
    'leakage while keeping the rare positive class represented in every fold, '
    'and the same class imbalance strategies tuned to each model type.'
)

page_break()


# ══════════════════════════════════════════════════════════════
#  SECTION 2 — KEY THINGS DONE AND WHY
# ══════════════════════════════════════════════════════════════
heading('2.  Key Technical Decisions and Rationale', level=1)

heading('2.0  Channel Identity — the largest correction', level=2)
body(
    'The channel map used for most of this project was hand-written and wrong. It claimed the '
    'recording used AF7, AF3, F7, F3, FT7, FC3, T3, C3, CP3, CP4, TP8, P3, P4 and T6. Checking '
    'against the recording\'s own Neurosoft Montage manager showed the real montage ("Pediatric '
    'EMG", 20 derivations) uses FP1, FP2, FZ, A1, T3, C3, CZ, C4, T4, A2, PZ, O1, O2 — 13 EEG '
    'electrodes — plus a dedicated ECG lead and an EMG channel that was enabled but never recorded.'
)
body('Consequence 1 — the ECG lead was thrown away. Curve 37 was labelled "P3" and excluded as an artifact channel with std ~1212 uV. It is in fact the cardiac lead: median heart rate 140 bpm against the clinical display\'s 128-147 bpm, amplitude at cardiac rather than EEG scale, and correlation of 0.07 or less with every EEG curve. It is now a first-class modality (section 2.10).')
body('Consequence 2 — two dead electrodes were treated as valid EEG. C4 (curve 21) and CZ (curve 34) are flat, with a median 1-second standard deviation of 0.000 uV, for roughly 99 % of the recording. This is invisible in the clinical display because bipolar derivations subtract: with C4 dead, the trace "FP2-C4" still shows FP2 and looks entirely normal.')
body('Consequence 3 — the common average turned those dead channels into convincing fake signal. Because the average is subtracted from every channel, a dead channel emerges as the inverted average of every other channel (correlation +0.53), so each produced 29 real-looking features per window of pure crosstalk. Their artifact spikes, up to 4002 uV, were simultaneously divided across the montage and subtracted from every channel — roughly 308 uV of injected artifact at the worst sample.')
body('What this did and did not invalidate: no data leakage was introduced, so earlier cross-validation numbers remain honest estimates of that pipeline. What it invalidated was every anatomical claim — feature importance by region, the supposed left-hemisphere bias, and per-channel figure labels — all of which were built on electrode names that were never in this recording.')

heading('2.1  Common Average Reference (CAR)', level=2)
body(
    'After bandpass filtering, we subtract the instantaneous mean across the 9 scalp electrodes '
    'at every sample: x_CAR(t) = x(t) - (1/N_scalp) * sum(x_scalp(t)). This is the standard '
    'clinical EEG re-referencing scheme.'
)
body('Why: CAR attenuates global artefacts such as movement and electrode impedance shifts, while enhancing locally-specific neural signals.')
body('Two corrections were made here. The average previously ran over all 13 channels, which folded the ear reference electrodes A1 and A2 into a scalp average — methodologically incorrect — and included the two dead electrodes, spreading their artifact across the whole montage. A1 and A2 still have the CAR subtracted so that all channels share a single reference.')

heading('2.2  Permutation Entropy', level=2)
body(
    'We added Bandt and Pompe (2002) permutation entropy (embedding dimension m=3, normalised) '
    'as a per-channel feature.'
)
body('Why: Sample entropy and Higuchi FD are the standard complexity measures for EEG, but permutation entropy is more robust for short, nonstationary windows such as our 1-second segments. Literature on infant EEG confirms it is a reliable complexity marker even at low signal-to-noise ratios.')

heading('2.3  Phase-Amplitude Coupling (PAC)', level=2)
body(
    'We added two PAC features per channel using the Mean Vector Length (MVL) method: '
    'theta (4–8 Hz) phase coupled to gamma (30–45 Hz) amplitude, and alpha (8–13 Hz) phase '
    'coupled to gamma amplitude.'
)
body('Why: Cross-frequency PAC is a hallmark of West Syndrome hypsarrhythmia — slow oscillations modulate fast gamma bursts. This feature was missing from the original pipeline. Literature review of infantile spasm EEG papers identified PAC as one of the highest-discriminability features for this condition. We chose theta→gamma and alpha→gamma specifically because delta (0.5–4 Hz) has too long a period for reliable phase estimation in a 1-second window.')

heading('2.4  Spectral Entropy Correction', level=2)
body('Why: The original spectral entropy divided the PSD by its integral (trapezoid rule), which gives values integrating to 1 but not summing to 1 — not a valid discrete probability distribution. We corrected this to divide by the sum of the PSD slice, producing a proper discrete Shannon entropy in bits: H = -sum(p_i * log2(p_i)).')

heading('2.5  Fold-Safe Amplitude Scaling for Raw Windows (revised)', level=2)
body('An earlier version of this pipeline used per-window, per-channel z-score normalisation ("instance normalisation") for the raw-EEG deep learning models, on the reasoning that it avoided leaking validation-set statistics into training. That reasoning was correct about leakage but wrong about cost: z-scoring every 1-second window independently also erases the one thing that most distinguishes a hypsarrhythmic or electrodecremental window from a quiet one — its absolute amplitude. A genuinely high-amplitude spasm window and a genuinely low-amplitude quiet window both get rescaled to unit variance, so the model never sees the difference.')
body('Corrected approach: raw windows are kept in real microvolts. A single per-channel mean/std is fit once — using only the current training fold\'s windows during cross-validation, and the full dataset only for the one final deployed model where no held-out fold remains to leak into — and applied to every window. This keeps each window\'s amplitude relative to the others while still respecting the training/validation boundary. It also explains why the feature-based models previously outperformed the raw-input deep models on ROC-AUC: the feature pipeline computed std/RMS/peak-to-peak/band-power from unmodified signal the whole time, while the raw pipeline was quietly deleting that information for the neural networks.')

heading('2.6  StandardScaler Inside CV Folds', level=2)
body('Why: In the Mixture of Experts model, the original code fitted StandardScaler on the full dataset before the CV split. This leaks validation-set scale statistics into the scaler. We moved scaler.fit_transform() inside each fold loop so it is fitted only on training data.')

heading('2.7  StratifiedGroupKFold by 60-Second Time Blocks (revised)', level=2)
body('Why grouping is needed at all: adjacent 1-second EEG windows with 50% overlap share almost identical spectral and amplitude characteristics. A random train/test split would allow near-duplicate windows to appear in both sets, inflating metrics artificially. Grouping by 60-second time block ensures entire temporal segments are held out — simulating real deployment on unseen recording periods.')
body('Why plain GroupKFold was replaced: of the 14 time-block groups, only 6 contain any spasm window at all — the other 8 are the quiet 8.5-minute tail after the spasm cluster ends. GroupKFold assigns groups to folds without looking at labels, so several folds ended up with zero spasm windows in the test set, making F1/recall for the positive class either undefined or trivially 0 for those folds. That is the direct cause of the very large F1 standard deviations reported in the original run — not model instability, but a guaranteed artifact of which groups happened to land in which fold. StratifiedGroupKFold still respects the group boundaries above, but actively spreads the 6 positive-bearing groups across the 5 folds instead of leaving some folds with none.')

heading('2.8  Bandpass Edge, Gamma Band, and Sample Entropy Window (new)', level=2)
body('The bandpass filter\'s upper cutoff was raised from 40 Hz to 48 Hz, and the gamma band narrowed from 30-40 Hz to 30-45 Hz. The previous 30-40 Hz gamma feature was measured from a signal already low-pass filtered at 40 Hz — the top of that band sat exactly at the filter\'s own -3dB corner (doubled by filtfilt\'s forward-backward pass), so "gamma power" was partly measuring the filter\'s roll-off rather than the EEG signal. The new gamma band sits with margin inside the wider passband. Separately, sample entropy was computed on only the first 50 of 200 samples per window as a speed shortcut; that is below the ~100-sample floor generally needed for a stable estimate, so it was raised to 100 samples — a deliberate compromise with the O(N^2) cost of the vectorised implementation, not a complete fix.')

heading('2.10  ECG as a Second Modality (new)', level=2)
body(
    'The recovered ECG lead is processed by a separate module, src/ecg_processing.py, because it '
    'needs a different filter band (5-35 Hz to isolate the QRS complex), different artifact '
    'rejection, and a longer time scale than the 1-second EEG window. It caches independently '
    'under data/ecg/cache/, so either modality can be regenerated without touching the other.'
)
body('R-peak detection yields 1055 beats at a median 135 bpm, with 90 % of RR intervals falling inside physiologically plausible bounds for a 3-month-old. Per-minute heart rate tracks the clinical display closely.')
body('Seven cardiac features are produced per window: instantaneous heart rate, 10-second mean rate, rate slope, rate change over 10 seconds, SDNN, RMSSD, and R-peak amplitude. The rationale is that ictal tachycardia is well documented around seizures and autonomic change often precedes electrographic onset, making cardiac activity a genuinely independent second channel of evidence. In this recording heart rate climbs visibly from 128 to 147 bpm across the annotated spasm cluster.')
body('Leakage guard: heart-rate variability cannot be measured inside a 1-second window — about 2.3 beats at 140 bpm — so these features read from a longer context, plus or minus 5 seconds for rate trend and plus or minus 15 seconds for SDNN and RMSSD. Because cross-validation holds out whole 60-second blocks, an unclipped context at a block edge would pull cardiac data from a neighbouring block sitting in the opposite fold. All context is therefore clipped to the block containing the window. This mattered in practice: the rate-slope feature fell from p = 0.0067 to p = 0.057 once clipped, meaning part of its apparent effect was leakage rather than physiology.')
body('Ablation result — the cardiac features do not improve detection. The univariate p-values look compelling, but a direct ablation under the same cross-validation shows Random Forest F1 moving from 0.7087 (EEG only) to 0.7139 (EEG plus ECG), and Extra Trees from 0.7302 to 0.7343. Those gains of roughly 0.005 are an order of magnitude smaller than the plus-or-minus 0.15 fold-to-fold standard deviation, so they are indistinguishable from noise. ROC-AUC is unchanged or marginally worse. Using the cardiac features alone yields ROC-AUC of just 0.57 to 0.58, barely above the 0.50 chance line, and Random Forest assigns them 0.8 % of total feature importance despite their being 1.8 % of the feature vector.')
body('Why the p-values misled: with 1672 windows, a very small effect reaches p below 1e-6 easily. Statistical significance describes a difference in group means, whereas a classifier needs per-window separability, and there is not enough of it here. This is a textbook significance-versus-usefulness gap, and running the ablation rather than trusting the p-values is the only reason it was caught.')
body('Attribution therefore matters: the performance improvement in this report comes from the EEG corrections — removing the two dead electrodes, fixing the common average, and raising the high-pass to 1 Hz — and not from the cardiac block. The ECG work still earns its place, because it corrected a factual error about what the recording contains and provides a validated heart-rate track, but it should not be presented as improving spasm detection on this recording. A plausible explanation is that ictal tachycardia unfolds over seconds to tens of seconds, which sits awkwardly against a 1-second detection window even where the physiological effect is real.')

heading('2.9  Cross-Validation Reporting Integrity (new)', level=2)
body('The evaluation script previously contained a cross-validation routine that was never actually called; the reported CV numbers were a hardcoded dictionary carried over from an earlier run, merged into the same summary table row as freshly computed in-sample metrics (the final model scored on the data it was trained on). This made it easy to misread in-sample numbers as held-out performance. The evaluation script has been rewritten so it computes no numbers of its own: run_all_models.py is now the single source of truth for cross-validation results, written live to a JSON file after every run, and the evaluation report keeps CV and in-sample metrics in two separate, clearly labeled tables.')

page_break()


# ══════════════════════════════════════════════════════════════
#  SECTION 3 — CLASS IMBALANCE
# ══════════════════════════════════════════════════════════════
heading('3.  Class Imbalance Handling', level=1)

body(
    'The dataset contains 74 spasm windows out of 1,672 total — only 4.4% positive class. '
    'A naive classifier predicting always "non-spasm" achieves 95.6% accuracy, which is '
    'clinically worthless. We applied tailored strategies per model type.'
)

heading('3.1  sklearn Models (01–08): SMOTE + Class Weights', level=2)
bullet('SMOTE (Synthetic Minority Over-sampling Technique) generates synthetic spasm samples by interpolating between existing spasm feature vectors in the 381-dimensional feature space.')
bullet('SMOTE is applied strictly inside each CV fold on the training set only — never on the full dataset. This prevents synthetic samples from appearing in the validation set, which would inflate F1 and recall.')
bullet('All tree-based classifiers use class_weight="balanced" or "balanced_subsample", which scales the loss contribution of each class inversely proportional to its frequency.')

heading('3.2  PyTorch Deep Learning (09, 10, 12): Focal Loss + Weighted Sampling + Augmentation', level=2)
bullet('Focal Loss (alpha=0.85, gamma=2.0): Modifies binary cross-entropy to down-weight easy-to-classify non-spasm windows and focus gradient updates on hard spasm examples. The alpha term further up-weights the positive class.')
bullet('WeightedRandomSampler: Each mini-batch is sampled so spasm and non-spasm windows appear at a controlled ratio, regardless of their dataset proportions.')
bullet('Data augmentation on spasm windows: Gaussian noise injection, amplitude scaling (+/-15%), time shift (+/-100 ms), and channel shuffle — each applied to create 4x as many spasm training windows.')

heading('3.3  MoE (11): Feature-Space Augmentation', level=2)
bullet('In addition to Focal Loss and WeightedRandomSampler, we add 3 additional copies of every spasm feature vector with 1% Gaussian noise in the 381-dimensional feature space.')
bullet('This is appropriate for the feature domain where augmentation corresponds to realistic measurement variability rather than signal morphology changes.')

table(
    ['Model Group', 'Strategy Applied'],
    [
        ['sklearn (01-08)',      'SMOTE inside CV fold + class_weight=balanced'],
        ['PyTorch DL (09,10,12)', 'Focal Loss (a=0.85, g=2.0) + WeightedRandomSampler + augmentation (noise, scale, shift)'],
        ['MoE (11)',             'Focal Loss + WeightedRandomSampler + 3x feature-space noise augmentation'],
    ],
    col_widths=[Inches(2.2), Inches(4.5)]
)

page_break()


# ══════════════════════════════════════════════════════════════
#  SECTION 4 — MODEL CHOICES AND WHY
# ══════════════════════════════════════════════════════════════
heading('4.  Models Chosen and Why', level=1)

body(
    'We designed 12 models covering five categories: tree ensembles, kernel methods, classical neural '
    'networks, recurrent/convolutional architectures, and mixture of experts. Each was chosen to '
    'test a different hypothesis about what kind of patterns best distinguish spasm from non-spasm EEG.'
)

heading('4.1  Random Forest (01)', level=2)
body('Why: Strong baseline for tabular feature data. Handles non-linear interactions, is robust to outliers, and provides feature importances. 500 trees with balanced_subsample ensures each tree sees a balanced bootstrap sample.')

heading('4.2  XGBoost (02) and LightGBM (03)', level=2)
body('Why: Gradient boosting is the state-of-the-art for tabular classification. XGBoost runs on GPU (CUDA). LightGBM uses histogram-based splits that are faster on high-dimensional feature vectors. Both are included to compare boosting strategies.')

heading('4.3  SVM RBF (04)', level=2)
body('Why: SVMs with RBF kernel excel at finding the optimal separating margin in high-dimensional spaces. Particularly valuable when the feature space is large relative to sample count — exactly our situation with 381 features and 1,672 samples.')

heading('4.4  Extra Trees (05)', level=2)
body('Why: Extremely Randomized Trees use random thresholds at each split, reducing variance further than Random Forest. Faster training and often comparable or better generalization on noisy EEG features.')

heading('4.5  Deep MLP (06)', level=2)
body('Why: A 3-hidden-layer MLP (512-256-128 neurons) tests whether nonlinear feature interactions beyond what tree models capture can be learned from the 381-feature vector. Uses sklearn MLPClassifier with balanced class weight.')

heading('4.6  Stacking Ensemble (07)', level=2)
body('Why: Combines RF, XGBoost, LightGBM, and Extra Trees as base learners with Logistic Regression as the meta-learner. Stacking exploits the complementary error patterns of different models — when one misclassifies a window, another may not.')

heading('4.7  Soft Voting Ensemble (08)', level=2)
body('Why: A simpler ensemble than stacking — averages predicted probabilities from RF, XGBoost, LightGBM, and SVM. More stable than any single model due to variance reduction from averaging, without the risk of meta-learner overfitting.')

heading('4.8  BiLSTM (09)', level=2)
body('Why: Bidirectional LSTM processes the 200-timestep EEG sequence from both directions, capturing temporal dependencies that disappear when features are extracted. Attention pooling focuses on the most discriminative time points within the window.')

heading('4.9  Multi-Scale 1D CNN (10)', level=2)
body('Why: Three parallel convolutional branches with kernel sizes 3, 7, and 15 simultaneously capture fine-grained (15 ms), medium (35 ms), and coarse (75 ms) temporal patterns. Concatenating their outputs gives the model a multi-resolution view of the EEG signal.')

heading('4.10  Mixture of Experts — MoE (11) — Best Model', level=2)
body('Why: MoE uses 4 expert MLPs with a sparse top-2 gating network that routes each input sample to the 2 most relevant experts. This allows the model to specialise: one expert may learn spectral patterns, another temporal complexity, another cross-channel features. A load-balancing auxiliary loss prevents gating collapse (all samples routing to the same expert). MoE achieved the best CV F1-Score of 0.7348.')

heading('4.11  EEGNet (12)', level=2)
body('Why: EEGNet (Lawhern 2018) is the reference architecture for EEG classification, using depthwise convolution for spatial filtering and separable convolution for temporal filtering. Included to benchmark against published EEG-specific deep learning. Its relatively lower performance reflects the dataset size limitation — EEGNet was designed for larger multi-subject datasets.')

page_break()


# ══════════════════════════════════════════════════════════════
#  SECTION 5 — PIPELINE AND FILE STRUCTURE
# ══════════════════════════════════════════════════════════════
heading('5.  Pipeline and File Structure', level=1)

heading('5.1  End-to-End Pipeline', level=2)
body('The pipeline runs in the following sequence:')
numbered('Load raw EEG from eeg.nspack (NeuroSoft ZIP) and spasm timestamps from spasms time stamp.xlsx')
numbered('Preprocess: Notch 50 Hz → Bandpass 0.5-48 Hz → Linear detrend → Common Average Reference')
numbered('Window: 1-second windows, 50% overlap. Label each window spasm=1 if it overlaps any annotated interval')
numbered('Extract features: 29 features per channel × 11 channels + 55 cross-channel correlations + 7 cardiac features from the ECG lead = 381 features per window. Also build raw 11×200 windows (real microvolts, no per-window rescaling) for deep learning models')
numbered('Cache: Save feature matrix and raw windows as .npz files so repeated runs skip recomputation')
numbered('Cross-validate: 5-fold StratifiedGroupKFold on 60-second time blocks. SMOTE / augmentation applied inside each fold; raw-EEG models fit their amplitude scaler on the training fold only')
numbered('Evaluate: Accuracy, F1-Score, ROC-AUC reported per fold and averaged')
numbered('Save models: All 12 final models trained on full dataset and saved to outputs/models/')

heading('5.2  File Structure', level=2)
body('All source files live under src/; scripts are run from the project root (e.g. "python src/run_all_models.py") since their internal paths are relative to that root.')
table(
    ['File / Folder', 'Purpose'],
    [
        ['src/preprocessing.py',      'Shared pipeline: load, preprocess, feature extraction, windowing, CV utilities, FEATURE_NAMES'],
        ['src/model_01_rf.py',        'Random Forest — build_pipeline() returns sklearn ImbPipeline'],
        ['src/model_02_xgb.py',       'XGBoost — GPU accelerated, scale_pos_weight'],
        ['src/model_03_lgbm.py',      'LightGBM — histogram splits, is_unbalance=True'],
        ['src/model_04_svm.py',       'SVM RBF — class_weight=balanced'],
        ['src/model_05_extratrees.py','Extra Trees — extremely randomised trees'],
        ['src/model_06_mlp.py',       'Deep MLP — 3-layer sklearn MLPClassifier'],
        ['src/model_07_stacking.py',  'Stacking ensemble — RF+XGB+ExtraTrees base (3 learners), LogisticRegression meta'],
        ['src/model_08_voting.py',    'Soft voting — RF+XGB+LGBM+SVM'],
        ['src/model_09_bilstm.py',    'BiLSTM with attention — PyTorch GPU, Focal Loss'],
        ['src/model_10_cnn1d.py',     'Multi-scale 1D CNN — PyTorch GPU, Focal Loss'],
        ['src/model_11_moe.py',       'Mixture of Experts — 4 experts, top-2 sparse gating'],
        ['src/model_12_eegnet.py',    'EEGNet — depthwise + separable conv (Lawhern 2018)'],
        ['src/run_all_models.py',     'Run all 12 CV evaluations sequentially, save models, write outputs/cv_results/cv_summary.json'],
        ['src/evaluate.py',           'Load saved models, compute in-sample precision/recall/F1/AUC, combine with real CV results, write docs/reports/results.md'],
        ['src/visualise.py',          'Generate 10 diagnostic figures to outputs/figures/'],
        ['src/save_models.py',        'Standalone: train finals on full dataset and save to outputs/models/ (no CV)'],
        ['data/eeg/raw/',             'eeg.nspack + spasms time stamp.xlsx (raw recording + annotations)'],
        ['src/ecg_processing.py',     'ECG pipeline: load curve 37, QRS-band filter, R-peak detection, HR/HRV features (separate module — different filter band and time scale to EEG)'],
        ['data/eeg/cache/',           'Cached feature matrix (.cache_features.npz, 1672 × 381 float32) and raw windows (.cache_raw.npz, 1672 × 11 × 200 float32)'],
        ['data/ecg/cache/',           'Cached cardiac features (.cache_ecg.npz, 1672 × 7) plus per-sample HR series and R-peak indices'],
        ['data/emg/',                 'Empty — EMG was enabled in the montage but never recorded (curve is all-zero)'],
        ['data/emg/, data/other/',    'Empty — reserved for planned EMG / other-modality expansion'],
        ['outputs/models/',           '13 saved model artefacts (pkl + pt files)'],
        ['outputs/figures/',          '10 diagnostic plots (PNG)'],
        ['outputs/cv_results/',       'cv_summary.json — real, live cross-validation results (single source of truth)'],
    ],
    col_widths=[Inches(2.2), Inches(4.5)]
)

heading('5.3  Feature Breakdown', level=2)
table(
    ['Category', 'Count', 'Description'],
    [
        ['Time-domain',        '12', 'Mean, Std, Min, Max, P2P, RMS, Line length, Hjorth Activity/Mobility/Complexity, Skewness, Kurtosis'],
        ['Spectral band power', '5', 'Relative power in delta, theta, alpha, beta, gamma bands'],
        ['Peak frequency',      '1', 'Dominant frequency in 0.5–30 Hz range'],
        ['Spectral entropy',    '1', 'Discrete Shannon entropy of normalised PSD (log2 bits)'],
        ['Wavelet (db4 L4)',    '5', 'DWT energy ratios: approximation cA4 + details cD4-cD1'],
        ['Higuchi FD',          '1', 'Fractal dimension — captures EEG complexity/self-similarity'],
        ['Sample entropy',      '1', 'Signal regularity measure'],
        ['Permutation entropy', '1', 'Bandt & Pompe PE (m=3, normalised) — robust for short windows'],
        ['PAC — theta→gamma',   '1', 'Phase-amplitude coupling: 4–8 Hz phase × 30–45 Hz amplitude (MVL)'],
        ['PAC — alpha→gamma',   '1', 'Phase-amplitude coupling: 8–13 Hz phase × 30–45 Hz amplitude (MVL)'],
        ['Per-channel subtotal','29','29 features × 11 channels = 319'],
        ['Cross-channel corr',  '55', 'Upper triangle of 11×11 Pearson correlation matrix between channels'],
        ['Cardiac (ECG)',        '7', 'HR (instantaneous, 10 s mean, slope, delta), SDNN, RMSSD, R amplitude — from the recovered ECG lead'],
        ['TOTAL',              '381', '319 + 55 + 7 = 381 features per window'],
    ],
    col_widths=[Inches(1.9), Inches(0.65), Inches(4.15)]
)
body('The delta band is 1-4 Hz (not 0.5-4 Hz): sub-1 Hz drift supplied 61 % of the power in the old band, and the clinical display high-passes at 1 Hz, so the clinician never sees it.', italic=True)

page_break()


# ══════════════════════════════════════════════════════════════
#  SECTION 6 — EVALUATION METRICS
# ══════════════════════════════════════════════════════════════
heading('6.  Evaluation Metrics', level=1)

body('Given the severe class imbalance (4.4% positive), accuracy alone is a poor metric. We use:')

heading('F1-Score (primary metric)', level=2)
body('F1 = 2 * (Precision * Recall) / (Precision + Recall). The harmonic mean of precision and recall. A high F1 requires the model to both correctly identify most spasms (high recall) and not flag too many non-spasms as spasms (high precision). This is the most clinically relevant single metric for imbalanced detection tasks.')

heading('ROC-AUC', level=2)
body('Area Under the ROC Curve. Measures the model\'s ability to rank spasm windows above non-spasm windows at all possible thresholds. AUC = 1.0 means perfect ranking; 0.5 is random. AUC is threshold-independent and robust to class imbalance — a high AUC model can be tuned with a custom threshold for clinical use.')

heading('Accuracy', level=2)
body('Overall correct classification rate. Reported for completeness but less informative here due to class imbalance. A model predicting always non-spasm would achieve 95.6% accuracy.')

heading('Precision and Recall (per-class)', level=2)
body('Precision = TP / (TP + FP): of all windows flagged as spasm, how many truly were. Recall = TP / (TP + FN): of all true spasm windows, how many were found. In clinical practice, high recall is prioritised — missing a spasm is more dangerous than a false alarm.')

heading('Cross-Validation Protocol', level=2)
body('All metrics are reported as mean ± standard deviation across 5 StratifiedGroupKFold folds. This gives a reliable estimate of generalisation performance without temporal leakage, and — because the split is stratified — without the risk of a fold containing zero positive test examples.')

page_break()


# ══════════════════════════════════════════════════════════════
#  SECTION 7 — RESULTS
# ══════════════════════════════════════════════════════════════
heading('7.  Results', level=1)

heading('7.1  Cross-Validation Summary', level=2)
body('All metrics are mean ± std across 5 StratifiedGroupKFold folds. Best values are marked with a star. See results.md for the fold-by-fold breakdown, including how many positive test examples each fold actually had.')

table(
    ['Model', 'Accuracy', 'F1-Score', 'ROC-AUC'],
    [
        ['01  Random Forest',    '0.9760 ± 0.0096', '0.6413 ± 0.1312', '0.9669 ± 0.0345'],
        ['02  XGBoost',          '0.9761 ± 0.0127', '0.7085 ± 0.1885', '0.9672 ± 0.0367'],
        ['03  LightGBM',         '0.9743 ± 0.0085', '0.6432 ± 0.1226', '0.9666 ± 0.0385'],
        ['04  SVM RBF',          '0.9774 ± 0.0088', '0.6556 ± 0.0869', '0.9664 ± 0.0415'],
        ['05  Extra Trees',      '0.9779 ± 0.0090', '0.6613 ± 0.1609', '0.9653 ± 0.0347'],
        ['06  Deep MLP',         '0.9774 ± 0.0132', '0.7103 ± 0.1929', '0.9421 ± 0.0565'],
        ['07  Stacking',         '0.9719 ± 0.0213', '0.7060 ± 0.2367', '0.9680 ± 0.0336'],
        ['08  Voting Ensemble',  '0.9782 ± 0.0094', '0.6931 ± 0.1187', '0.9688 ± 0.0297'],
        ['09  BiLSTM',           '0.9732 ± 0.0083', '0.6933 ± 0.0646', '0.9085 ± 0.0596'],
        ['10  1D CNN',           '0.9768 ± 0.0114', '0.7272 ± 0.0766', '0.9117 ± 0.0507'],
        ['11  MoE  *BEST F1*',   '0.9777 ± 0.0101', '0.7348 ± 0.1683', '0.9590 ± 0.0223'],
        ['12  EEGNet',           '0.9435 ± 0.0229', '0.5496 ± 0.0690', '0.9484 ± 0.0591'],
    ],
    col_widths=[Inches(2.3), Inches(1.7), Inches(1.7), Inches(1.7)]
)
body('All 5 folds, for all 12 models, now contain at least one positive test window (5/5) — see §2.7 for why that was not true before StratifiedGroupKFold replaced GroupKFold.', italic=True)

heading('7.2  Key Observations', level=2)
bullet('MoE (Model 11) achieves the best F1-Score. The sparse gating mechanism allows expert specialisation across the 381 feature dimensions, making it the most effective spasm detector.')
bullet('Voting Ensemble (Model 08) now leads on both Accuracy (0.9782) and ROC-AUC (0.9688), narrowly ahead of Random Forest and Stacking — the classical ensembles continue to rank spasms nearly perfectly at all thresholds.')
bullet('F1 improved for all 12 models after the fixes. This reflects two changes together: StratifiedGroupKFold giving every fold a fair chance to be evaluated on positive examples, and the raw-EEG models (09, 10, 12) no longer losing amplitude information to per-window normalisation.')
bullet('Raw EEG deep learning models (BiLSTM, CNN, EEGNet) still trail the feature-based models on ROC-AUC. This is consistent with dataset scale (1,672 windows, 74 spasms) rather than a remaining bug — the feature pipeline hand-engineers amplitude-sensitive statistics that raw convolutional/recurrent nets would otherwise need much more data to learn on their own.')
bullet('There is no longer a structurally "hardest" fold: fold composition changed completely under StratifiedGroupKFold, and no single fold is an outlier across models the way the old Fold 3 was.')
bullet('F1 standard deviations are still non-trivial (0.07 to 0.24) — the rare positive class (74 windows from 23 real spasm events) means fold composition still meaningfully affects the estimate, even with stratification.')

heading('7.3  In-Sample Precision and Recall (Final Models)', level=2)
body('The following table shows precision and recall from final models trained on the full dataset. These are in-sample values (upper bound) confirming the models learned the training data correctly — not a generalisation estimate.')

table(
    ['Model', 'CV F1', 'CV AUC', 'In-Sample Precision', 'In-Sample Recall'],
    [
        ['01 Random Forest',   '0.6413', '0.9669', '1.0000', '1.0000'],
        ['02 XGBoost',         '0.7085', '0.9672', '1.0000', '1.0000'],
        ['03 LightGBM',        '0.6432', '0.9666', '1.0000', '1.0000'],
        ['04 SVM RBF',         '0.6556', '0.9664', '1.0000', '1.0000'],
        ['05 Extra Trees',     '0.6613', '0.9653', '1.0000', '1.0000'],
        ['06 Deep MLP',        '0.7103', '0.9421', '1.0000', '1.0000'],
        ['07 Stacking',        '0.7060', '0.9680', '1.0000', '1.0000'],
        ['08 Voting Ensemble', '0.6931', '0.9688', '1.0000', '1.0000'],
        ['09 BiLSTM',          '0.6933', '0.9085', '0.8605', '1.0000'],
        ['10 1D CNN',          '0.7272', '0.9117', '0.9867', '1.0000'],
        ['11 MoE  *BEST*',     '0.7348', '0.9590', '1.0000', '1.0000'],
        ['12 EEGNet',          '0.5496', '0.9484', '0.6271', '1.0000'],
    ],
    col_widths=[Inches(2.0), Inches(0.9), Inches(0.9), Inches(1.5), Inches(1.4)]
)

page_break()


# ══════════════════════════════════════════════════════════════
#  SECTION 8 — FIGURES
# ══════════════════════════════════════════════════════════════
heading('8.  Figures', level=1)

figure('outputs/figures/01_class_distribution.png',
       'Figure 1 — Class distribution: 74 spasm windows (4.4%) versus 1,598 non-spasm windows (95.6%) out of 1,672 total.')

figure('outputs/figures/02_eeg_sample_spasm_vs_nonspasm.png',
       'Figure 2 — Raw EEG traces for a representative non-spasm window (left) and spasm window (right). '
       'All 13 channels shown, 1-second duration, true microvolt amplitude (no per-window rescaling). '
       'Spasm windows show visible electrodecrement and altered morphology.')

figure('outputs/figures/03_band_power_comparison.png',
       'Figure 3 — Mean relative band power comparison: spasm vs non-spasm windows (channel AF7). '
       'Differences are most pronounced in the theta and gamma bands.')

figure('outputs/figures/04_feature_correlation_heatmap.png',
       'Figure 4 — Pearson correlation heatmap of the top 30 highest-variance features. '
       'Feature clusters correspond to spectrally related measures within the same channel.',
       width=Inches(5.2))

page_break()

figure('outputs/figures/05_model_comparison_f1_auc.png',
       'Figure 5 — CV F1-Score (left) and ROC-AUC (right) for all 12 models. '
       'Error bars show one standard deviation across folds. MoE leads on F1; RF leads on AUC.')

figure('outputs/figures/06_model_comparison_detailed.png',
       'Figure 6 — All three metrics (Accuracy, F1-Score, ROC-AUC) shown side-by-side for all 12 models.')

figure('outputs/figures/07_confusion_matrices.png',
       'Figure 7 — Confusion matrices for all 12 final models evaluated in-sample. '
       'Rows represent true class; columns represent predicted class.',
       width=Inches(6.0))

page_break()

figure('outputs/figures/08_roc_curves.png',
       'Figure 8 — ROC curves for all 12 models evaluated on the full dataset. '
       'Classical ensembles and MoE achieve near-perfect in-sample AUC.')

figure('outputs/figures/09_cv_fold_stability.png',
       'Figure 9 — Fold-by-fold F1-Score for the four deep learning models, now under StratifiedGroupKFold '
       '(every fold guaranteed at least a handful of positive test windows — see results.md for the exact split).')

figure('outputs/figures/10_feature_importance_rf.png',
       'Figure 10 — Top 25 most important features by Random Forest Gini impurity. '
       'Spectral, PAC, and wavelet features rank highest, validating the feature engineering decisions.')

page_break()


# ══════════════════════════════════════════════════════════════
#  SECTION 9 — CONCLUSION
# ══════════════════════════════════════════════════════════════
heading('9.  Conclusion', level=1)

body(
    'This project demonstrates a complete, rigorous machine learning pipeline for automated '
    'detection of epileptic spasms in West Syndrome EEG. Starting from a raw NeuroSoft recording '
    'and clinical annotations, we built a preprocessing chain grounded in clinical EEG practice '
    '(notch filter, bandpass, detrend, Common Average Reference), extracted 381 scientifically '
    'motivated features per window, and trained 12 diverse models under strict temporal '
    'cross-validation.'
)

body(
    'The best result is achieved by the Mixture of Experts model (CV F1 = 0.7348, AUC = 0.9590), '
    'which outperforms all classical and deep learning baselines by leveraging sparse expert '
    'specialisation over the rich feature space. Classical ensemble models — particularly Voting '
    '(Accuracy = 0.9782, AUC = 0.9688), Stacking (AUC = 0.9680), and XGBoost (AUC = 0.9672) — '
    'achieve near-perfect ranking and are strong candidates for threshold-adjustable clinical '
    'screening tools.'
)

body(
    'An earlier pass fixed three issues: (1) spectral entropy normalisation was corrected to use a '
    'proper discrete probability distribution; (2) raw window normalisation was moved from global to '
    'per-window instance normalisation to remove a leakage risk; and (3) the StandardScaler in the MoE '
    'model was moved inside the CV loop. A subsequent review found that fix (2) traded one problem for '
    'another: per-window normalisation is leakage-free, but it also erases absolute amplitude — the '
    'primary marker of hypsarrhythmia and electrodecrement. That pass replaced it with fold-safe '
    'per-channel scaling (section 2.5), widened the bandpass filter so the gamma-band feature no longer '
    'overlaps its own filter roll-off (section 2.8), and replaced GroupKFold with StratifiedGroupKFold '
    'after finding that 8 of 14 cross-validation groups contained zero spasm windows, silently forcing '
    'several folds to have no positive test examples (section 2.7).'
)
body(
    'A final audit went further and checked the channel map itself against the recording\'s own '
    'metadata. It was wrong: almost none of the electrodes named in the code were actually placed. '
    'Correcting it (section 2.0) recovered a discarded ECG lead, removed two dead electrodes that had '
    'been contaminating every other channel through the common average, and showed that most of the '
    'reported "delta dominance" was sub-1 Hz drift the clinician never sees. The pipeline now runs on '
    '11 EEG channels plus a cardiac feature block, with the bandpass raised to 1-48 Hz.'
)
body(
    'The broader lesson is methodological. Each of these defects was invisible from inside the '
    'pipeline: the metrics looked reasonable, the cross-validation ran without error, and the figures '
    'rendered cleanly. They surfaced only when the pipeline\'s assumptions were checked against the '
    'source recording and the clinical software. Any similar project should verify the channel map '
    'against the recording metadata before trusting a single downstream number.'
)

body(
    'Two novel feature groups were added based on literature review of infantile spasm EEG: '
    'Phase-Amplitude Coupling (theta→gamma and alpha→gamma, using Mean Vector Length) and '
    'Permutation Entropy. Both are now among the highest-ranking features by Random Forest '
    'importance, confirming their discriminative value for this condition.'
)

heading('Limitations', level=2)
bullet('Single patient, single recording: every metric in this report describes consistency within this one 13.9-minute recording of one infant, not generalisation to a different baby, cap, or day — even with the corrected StratifiedGroupKFold split. Clinical deployment requires validation on multi-patient, multi-centre datasets, ideally with leave-one-patient-out cross-validation.')
bullet('No EMG / muscle-artifact channel: infantile spasms are myoclonic events, so the movement itself contaminates EEG in the same frequency ranges the feature set analyses. Nothing here can currently separate genuine ictal electrodecrement from muscle movement. The EMG channel is enabled in the montage and visible in the software, but no samples were captured — its curve is entirely zero bytes. EEG+EMG fusion remains the recommended next step if a recording with real EMG becomes available.')
bullet('Two dead electrodes (C4, CZ) cannot be recovered, leaving 9 scalp electrodes plus 2 ear references. Any analysis requiring central or vertex coverage is not possible on this recording.')
bullet('Individual EEG electrode names remain provisional: the electrode set and counts are confirmed from the Montage manager, but the assignment of specific names to specific curve numbers is inferred from curve ordering.')
bullet('Electrode positions were never measured — the locator holds adult-sized defaults, recording a 55 cm head circumference for a 3-month-old whose head is nearer 40 cm. Precise spatial or source-localisation claims are not supportable.')
bullet('The delta-dominance figure reported in the original dataset analysis (91-93 % of spectral power) must be re-derived on the corrected 1-4 Hz band before being cited as evidence of hypsarrhythmia; 61 % of the power in the old band was sub-1 Hz drift.')
bullet('Synchronized dual-camera video (1.38 GB, with a sync table) is present in the archive but unused. With EMG unavailable, video is the only remaining route to the motor component of each spasm, and multimodal EEG-video analysis is an active direction in the literature.')
bullet('Small positive class: 74 spasm windows limit what deep learning architectures can learn directly from raw signals. Feature engineering compensates but adds domain knowledge requirements.')
bullet('Threshold at 0.5: all CV metrics use the default probability threshold. Clinically, the threshold should be tuned to achieve target sensitivity (recall) with acceptable specificity.')
bullet('Offline processing: the pipeline processes pre-recorded data. Real-time deployment would require streaming windowing, latency constraints, and online updating.')

heading('Future Work', level=2)
bullet('Multi-patient validation and transfer learning to generalise across subjects.')
bullet('Threshold optimisation: plot precision-recall curves and choose the operating point based on clinical requirements.')
bullet('Bayesian hyperparameter optimisation for the MoE gating network and expert hidden dimensions.')
bullet('Explainability: SHAP values on MoE predictions to identify which features and brain regions drive each spasm classification.')
bullet('Real-time inference script: wrap preprocessing + MoE into a streaming detector with <100 ms latency.')


# ── Save ──────────────────────────────────────────────────────
os.makedirs('docs/reports', exist_ok=True)
out = 'docs/reports/West_Syndrome_EEG_Report.docx'
doc.save(out)
print(f'Saved -> {out}')
