# Handwriting Biometric Project — Every Step, Clearly

**Task actually performed:** *writer identification* — given one handwritten page, decide **which of the 40 writers** wrote it.
(See [Limitations](#8-limitations-to-state-honestly) about the word "verification" in the project title.)

All numbers in this file come from the result files currently in the project folders.

---

## Contents
1. [Project map](#1-project-map)
2. [Step 0 — The dataset](#2-step-0--the-dataset)
3. [Step 1 — Patches (`2_patched`)](#3-step-1--patches-2_patched)
4. [How patches become a page decision](#4-how-patches-become-a-page-decision)
5. [Step 2 — Base model + meta model (`3_meta_model`)](#5-step-2--base-model--meta-model-3_meta_model)
6. [Shared definitions (tuning, validation, overfitting, metrics)](#6-shared-definitions)
7. [Final results at a glance](#7-final-results-at-a-glance)
8. [Limitations to state honestly](#8-limitations-to-state-honestly)
9. [How to re-run everything](#9-how-to-re-run-everything)

---

## 1. Project map

```
handwriting_biometric/
├── dataset/done/<writer>/page_1..5.jpg     ← 200 original pages (40 writers × 5)
├── 2_patched/       Step 1: one page = ~20 patches of 224×224
├── 3_meta_model/    Step 2: base classifier + meta model on top
├── presentation/    slides, figures (incl. patch_probabilities_explained.png)
└── archive/         older work, kept for reference
```

| Step | Folder | One sample is… | Main idea |
|---|---|---|---|
| 1 | `2_patched` | a 224×224 patch at full resolution | many samples per writer, clear strokes, page = vote of its patches |
| 2 | `3_meta_model` | a page (its 40 writer probabilities) | second model learns from the first model's outputs |

---

## 2. Step 0 — The dataset

| Item | Value |
|---|---|
| Writers (classes) | **40** (folder names A … Z, AA … AN) |
| Pages per writer | **5** |
| Total pages | **200** |
| Typical page size | about 1,190 × 1,600 pixels, handwriting on ruled paper |
| Location | `dataset/done/<writer>/page_1 … page_5` |

---

## 3. Step 1 — Patches (`2_patched`)

### 3.1 Flow
```
200 pages (full resolution)
  │ 1. cut into 224×224 patches (no shrinking), keep the 20 most handwritten
  ▼
3,974 patches                                   2_patched/processed_patches/
  │ 2. pre-trained CNN (frozen) → feature vector per patch
  ▼
3,974 vectors                                   2_patched/features/
  │ 3. split 80:20 BY PAGE → 160 pages (3,176 patches) train, 40 pages (798 patches) test
  │ 4. StandardScaler → PCA → classifier   (17 classifiers × 4 tuning methods)
  │ 5. page decision = combine the page's patches (see section 4)
  ▼
results                                         2_patched/results/ml_classifiers_patch_results_<cnn>.xlsx
```

### 3.2 Why patches
- **More samples:** 200 pages give only 5 images per writer; cutting each page into ~20 patches gives ≈ **99 per writer**.
- **Clear handwriting:** each 224×224 patch is cut at full resolution, so pen strokes keep their real size and the CNN sees letter shapes, slant and stroke style.

### 3.3 Patch extraction rules (`code/extract_alexnet_patches.py`)
| Rule | Value | Why |
|---|---|---|
| Patch size | **224 × 224** pixels, non-overlapping grid | the CNNs' input size; handwriting keeps its real size |
| Page border skipped | 3% on every side | avoid scan shadows / page edges |
| Ruled lines | removed before measuring ink (long horizontal runs) | printed lines are not handwriting |
| Patches kept | the **20 with the most handwriting ink** (minimum 1% ink) | skip blank squares |
| Result | **3,974 patches**, 14–20 per page (mean 19.9) | ~20× more samples |

Figures: `2_patched/results/figures/1_page_to_patches.png` (a real page with its 224×224 grid, kept vs rejected patches) and `2_train_test_split.png` (80:20 split by page).

### 3.4 Feature extractors (all pre-trained on ImageNet, frozen)
| CNN | Layer used | Features per patch | Result file |
|---|---|---|---|
| AlexNet | FC7, no ReLU | 4,096 | `ml_classifiers_patch_results_alexnet.xlsx` |
| VGG16 | FC7, no ReLU | 4,096 | `..._vgg16.xlsx` |
| MobileNetV2 | global average pool | 1,280 | `..._mobilenet.xlsx` |
| ResNet50 | global average pool | 2,048 | `..._resnet50.xlsx` |
| EfficientNet-B0 | global average pool | 1,280 | `..._efficientnet.xlsx` |

### 3.5 Train / test split — by page (no leakage)
- For each writer: **4 pages → training, 1 page → testing** (chosen at random, seed 42).
- **All patches of a page stay on the same side.** A test page is never seen, not even partly, during training.
- Cross-validation is also **grouped by page**: Group K-Fold (5) and Stratified Group K-Fold (5).

Why not split patches randomly? Patches of the same page share the pen, paper and lighting; the model would recognise *the page*, not *the writer* → fake high accuracy (data leakage).

### 3.6 Model settings
| Part | Details |
|---|---|
| Pipeline | StandardScaler → PCA (32 / 64 / 96 / 128 components, tuned) → classifier, all fitted on training data only |
| Classifiers (17) | Logistic Regression, Perceptron, LDA, KNN, Decision Tree, Extra Trees, Random Forest, XGBoost, CatBoost, AdaBoost, Gradient Boosting (sklearn HistGradientBoosting), LightGBM, Voting, Stacking, SVM, Naive Bayes, Neural Network (MLP) |
| Tuning (4 per classifier) | Default · Grid Search · Random Search (20 trials) · Bayesian Optimization (Optuna TPE, 20 trials); slow models use fewer trials; XGBoost / CatBoost run on the GPU |

### 3.7 Results (best classifier per CNN)
| CNN | Best classifier | Patch accuracy (test) | **Page accuracy (test)** | Stratified Group 5-fold page accuracy | Fit status (page) |
|---|---|---|---|---|---|
| **AlexNet** | Logistic Regression | 62.8% | **95.0% (38/40)** | **92.0%** | GOOD FIT |
| MobileNetV2 | Stacking | 64.4% | 92.5% (37/40) | 92.0% | GOOD FIT |
| EfficientNet-B0 | LDA | 69.3% | 87.5% (35/40) | 91.5% | GOOD FIT (moderate gap) |
| ResNet50 | Stacking | 51.4% | 87.5% (35/40) | 87.5% | GOOD FIT (moderate gap) |
| VGG16 | LDA | 51.9% | 87.5% (35/40) | 81.5% | GOOD FIT (moderate gap) |

AlexNet top 3: Logistic Regression 95% · LDA 95% · Stacking 90% (test pages).

---

## 4. How patches become a page decision

### 4.1 Patch probabilities
For **one patch**, the classifier gives **40 numbers — one per writer — that add up to 1**: the model's **estimated probability** that the patch was written by each writer.
The **highest number is the patch's vote**.

**Which classifier gives them?** In the example below it is **Logistic Regression** (AlexNet patch features → StandardScaler → PCA 64 → Logistic Regression, C = 0.001 — the best model).
Logistic Regression is a probabilistic classifier: with 40 writers it is multinomial (softmax), so `predict_proba` returns true probabilities P(writer | patch) that add up to 1.

Example (real, test page AB/page_4, AlexNet + Logistic Regression):
```
one patch:  Writer AB 0.642 · AE 0.057 · F 0.040 · W 0.034 · P 0.034 · X 0.033 · other 34 writers 0.161
            → vote = AB
```

**Not every classifier gives true probabilities.** How the code (`class_scores` in `2_patched/code/ml_classifiers_patch_pipeline.py`) gets the 40 numbers for each classifier:

| Classifier | Where the 40 numbers come from | Real probabilities? |
|---|---|---|
| **Logistic Regression**, LDA, Naive Bayes, MLP | built-in probability model (`predict_proba`) | ✅ yes |
| Random Forest, Extra Trees, Decision Tree | share of training patches per writer in the tree leaves (averaged over trees) | ≈ yes (estimates) |
| XGBoost, CatBoost, LightGBM, Gradient Boosting, AdaBoost | softmax of the boosting scores | ≈ yes (estimates) |
| KNN | share of the k nearest neighbours that belong to each writer | ≈ rough estimates (e.g. 3 of 5 → 0.6) |
| **SVM** | SVM has no probabilities; `probability=True` adds a separate calibration step (Platt scaling) | ⚠️ calibrated estimates |
| **Perceptron** | no `predict_proba`; the code applies **softmax to its raw scores** so the numbers add up to 1 | ❌ not real probabilities, only normalised scores |
| Voting (soft), Stacking | combine the members' probabilities | ≈ yes |

The values are the model's *estimates*: they can be over- or under-confident, so they are not guaranteed exact chances.

**Short answer if asked "which classifier gives 40 probabilities?":** *Logistic Regression — it is a probabilistic classifier and, for 40 writers, uses softmax, so each patch gets 40 probabilities that sum to 1.*

### 4.2 Two ways to combine a page's ~20 patches
| Method | How | Example AB/page_4 | All 40 test pages |
|---|---|---|---|
| **Majority voting** (no probabilities) | each patch = 1 vote for its top writer; most votes wins | AB 10 votes, X 2, AE 2, AH 2, … → **AB ✔** | **37/40 = 92.5%** |
| **Probability averaging** (used in the result files) | average each writer's probability over the page's patches; highest average wins | AB 0.253, AE 0.085, AH 0.079 → **AB ✔** | **38/40 = 95.0%** |
| Single patch alone | — | 10 of 20 patches correct | 501/798 = **62.8%** |

### 4.3 Why page accuracy is higher than patch accuracy
Correct patches **agree** on the same writer; wrong patches are **scattered** over many different writers.
A page is right as soon as its true writer gets more votes than any *single* other writer — it does not need more than half.

Slide for presentation: `presentation/figures/patch_probabilities_explained.png`
(regenerate with `python presentation/make_patch_probability_slide.py`).

---

## 5. Step 2 — Base model + meta model (`3_meta_model`)

### 5.1 Data division (the faculty's blending scheme)
```
200 pages ─┬─ Training 1 = 160 ─┬─ Training 2 = 128 → BASE model trains here
           │                    └─ Testing 2  = 32  → final test of the META model
           └─ Testing 1  = 40

META training = base predictions on Training 2 (128) + Testing 1 (40) = 168 pages
META testing  = base predictions on Testing 2 (32)
```
- Testing 2 = one page from each of **32 randomly chosen writers** (a 32-page stratified split is impossible with 40 writers).
- A "sample" is a whole page: all its patches move together.

### 5.2 Models
| Part | What |
|---|---|
| Base model | each of the 17 classifiers, default settings, StandardScaler + PCA |
| Meta model | StandardScaler + Logistic Regression |
| Meta input | the base model's **40 writer probabilities per page**, averaged over the page's patches |

### 5.3 Two variants
| Variant | Meta features for Training 2 | Comment |
|---|---|---|
| **META** (scheme as specified) | base model's predictions on Training 2 **itself** | over-confident: the base model has already seen these pages |
| **FIXED META** | **out-of-fold** predictions (3-fold inside Training 2, grouped by page) | the methodologically correct version |

Also reported: **OLD** (one model, Training 1 → Testing 1) and **BASE alone** (Training 2 → Testing 2).
Testing 2 is redrawn 3 times → mean ± std.

### 5.4 Results (best base classifier per run, Testing 2 accuracy, mean of 3)
| Run | Best | BASE alone | META | FIXED META |
|---|---|---|---|---|
| patched · AlexNet | LDA | 87.5% | 88.5% | **91.7%** |
| patched · EfficientNet-B0 | Voting | 91.7% | 93.8% | **94.8%** |
| patched · MobileNetV2 | Voting | 94.8% | 88.5% | **94.8%** |
| patched · ResNet50 | Logistic Regression | 93.8% | 90.6% | 90.6% |
| patched · VGG16 | Voting | 82.3% | 85.4% | **86.5%** |

Result files: `3_meta_model/patched*/results/ml_meta_model_patched*_results.xlsx`.

**Reading:** the meta model helps a little in some runs; the FIXED version is the one to trust. Testing 2 has only 32 pages (each page ≈ 3%), so differences of a few percent are within noise.

---

## 6. Shared definitions

### 6.1 Tuning rule (avoid overfitting)
Each search picks the setting with the **best validation accuracy among settings whose train − validation gap ≤ 0.15** (inner cross-validation on the training pages only). Test pages are never used for tuning.

### 6.2 Validation
| Name | What |
|---|---|
| Train-test split | 80:20 by page |
| Group K-Fold (5) | 5 rounds, each page is in the test part once; patches of a page stay together |
| Stratified Group K-Fold (5) | same, and every fold keeps all writers in proportion — **the most reliable number** |
| Inner CV | cross-validation inside the training pages, used only for tuning |

### 6.3 Overfitting / underfitting (our rule)
| Status | Rule |
|---|---|
| **HIGH overfitting** | train − test gap **or** CV train − validation gap **> 0.20** |
| MODERATE | gap > 0.10 |
| **Underfitting** | training accuracy < 0.50 |
| **GOOD FIT** | gap ≤ 0.10 and not underfitting |

Checked at two levels: **page** (the real task) and **patch** (stricter). These thresholds are our own reasonable choice, not a universal standard.

### 6.4 Metrics
| Metric | Meaning |
|---|---|
| Accuracy | share of correct predictions (patch level and page level) |
| Precision (macro) | of the samples predicted as writer X, how many really are X — averaged over writers |
| Recall (macro) | of writer X's samples, how many were found — averaged over writers |
| F1 (macro) | balance of precision and recall |
| ROC-AUC (macro, one-vs-rest) | how well the scores rank the right writer above the others (1.0 = perfect) |
| Confusion matrix | 40 × 40 table: true writer vs predicted writer |
| Training accuracy | accuracy on the training data — compared with test accuracy to detect overfitting |

---

## 7. Final results at a glance

| | Step 1 — patches (AlexNet) | Step 2 — meta model (patched, AlexNet, FIXED) |
|---|---|---|
| Best model | Logistic Regression | LDA base + Logistic Regression meta |
| Test accuracy | **95.0%** (38 / 40 pages) | 91.7% (32 pages, mean of 3 draws) |
| Cross-validated | **92.0%** (Stratified Group 5-fold) | — |
| Fit status | GOOD FIT | — |

**Main lesson:** cutting each page into full-resolution 224×224 patches (≈ 20× more samples, clear strokes) and combining the patches per page gives reliable writer identification without overfitting.

---

## 8. Limitations to state honestly

1. **Identification, not verification.** The system picks 1 of 40 known writers. It cannot answer "were these two pages written by the same person?" and cannot reject an unknown writer. Either name it *writer identification* or add a verification test (FAR / FRR / EER).
2. **Small test set.** 40 test pages → each page is 2.5%; "95%" is really about 89–100%. Report the cross-validated 92% next to it.
3. **Best of many models.** 17 classifiers × 4 tunings × 5 CNNs were tried; choose the model by cross-validation and treat the test score as a one-time check.
4. **Pen / paper / camera.** Each writer probably used the same pen, paper and lighting on all 5 pages; part of the signal may come from these, not only the handwriting.
5. **Meta model scheme.** The "as specified" META variant trains on over-confident predictions; FIXED META (out-of-fold) is the correct one. Testing 2 has only 32 pages.
6. **Overfitting thresholds** (0.10 / 0.20) are our own rule.

---

## 9. How to re-run everything

Run from the `handwriting_biometric` folder with the project's virtual environment.

```bash
# Step 1 — patches (AlexNet; other CNNs: extract_cnn_patches.py <cnn> and CNN=<cnn>)
venv/Scripts/python.exe 2_patched/code/extract_alexnet_patches.py
venv/Scripts/python.exe 2_patched/code/ml_classifiers_patch_pipeline.py

# Step 2 — base + meta model on patches
venv/Scripts/python.exe 3_meta_model/code/ml_meta_model_pipeline.py --data patched --cnn alexnet

# Slide: how patch probabilities become a page decision
venv/Scripts/python.exe presentation/make_patch_probability_slide.py
```

Note: when re-run for AlexNet, the patch pipeline writes `ml_classifiers_patch_results.xlsx`; the current file was renamed to `ml_classifiers_patch_results_alexnet.xlsx`.
