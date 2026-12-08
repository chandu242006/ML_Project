# Writer Identification from Handwritten Pages: The Whole Project Explained from Scratch

> **How to read this document.** It starts with plain-language ideas (Part 1), builds up every technical
> concept you need (Part 2), walks through the project in the exact order it runs (Part 3), explains each
> folder on its own (Part 4), and then explains **every Excel file, every sheet and every column**
> (Part 5). Parts 6–8 trace where each value comes from, show diagrams, and give you a ready-made viva
> script, a glossary and likely faculty questions.
>
> Everything here was checked against the actual files and the code that produced them
> (`1_normal/code`, `2_patched/code`, `3_meta_model/code`). Where the files themselves leave something
> unexplained, this document says so instead of guessing.
>
> **Folder names.** The three result folders in the project are `1_normal`, `2_patched` and
> `3_meta_model` (singular; you may have seen it written as "3_meta_models").

---

## Contents

- [Part 1 – Project overview](#part-1--project-overview)
- [Part 2 – Technical concepts from scratch](#part-2--technical-concepts-from-scratch)
- [Part 3 – The complete pipeline, step by step](#part-3--the-complete-pipeline-step-by-step)
- [Part 4 – The three folders, one at a time](#part-4--the-three-folders-one-at-a-time)
- [Part 5 – Every Excel file, sheet and column](#part-5--every-excel-file-sheet-and-column)
- [Part 6 – Where every value comes from (data tracing)](#part-6--where-every-value-comes-from-data-tracing)
- [Part 7 – Diagrams](#part-7--diagrams)
- [Part 8 – Final summary, viva script, glossary and faculty questions](#part-8--final-summary-viva-script-glossary-and-faculty-questions)

---

# Part 1 – Project overview

## 1.1 What is this project about?

This project teaches a computer to answer one question:

> **"Here is a page of handwriting. Which of the 40 known people wrote it?"**

This task is called **writer identification**. Handwriting is a *biometric*: like a fingerprint or a voice, it
is personal. Each person has a recognisable way of shaping letters, slanting words, spacing lines and pressing
the pen.

## 1.2 What problem does it solve, and why is it needed?

A human expert (a *forensic document examiner*) can compare handwriting, but it is slow, needs years of
training and can be subjective. A computer system that does this automatically is useful for:

- checking who wrote a disputed letter, will or note (forensics),
- verifying the author of exam scripts or signatures,
- organising historical archives where the writer of each page is unknown.

## 1.3 Main objective

Build and evaluate machine-learning systems that identify the writer of a handwritten page **from images alone**,
and measure carefully how well they work, including whether they really learned the handwriting or just
memorised the training pages (this is called *overfitting*, explained in Part 2).

## 1.4 Inputs and expected outputs

| | What it is in this project |
|---|---|
| **Input** | A photo/scan of a handwritten page (JPEG, roughly 1,190 × 1,600 pixels, ruled notebook paper) |
| **Known data** | 200 pages: **40 writers × 5 pages each**, stored in `dataset/done/<writer>/page_N.jpg` |
| **Writer names** | The 40 writers are labelled **A … Z** and **AA … AN** (26 + 14 = 40 labels) |
| **Output** | The predicted writer label for a page (e.g. "This page was written by writer **M**"), plus a probability for each of the 40 writers |
| **Evaluation output** | Excel workbooks reporting how often the predictions are right, measured in many ways |

## 1.5 The basic idea with a real-world example

Imagine a teacher who has seen 4 homework pages from each of 40 students. Given a new, unnamed page, the
teacher recognises the writer from habits: the curl of the "g", the slant, the size of the letters.

The computer does something similar in two stages:

1. **Describe** each image with numbers (a long list of numbers called a *feature vector*) using a
   pre-trained image network (a *CNN*, explained in Part 2). Similar-looking handwriting produces similar
   numbers.
2. **Decide** the writer from those numbers using a *classifier* (a decision-making algorithm), which first
   learns from pages whose writers are known (*training*) and is then checked on pages it has never seen
   (*testing*).

## 1.6 What do "Normal", "Patched" and "Meta Model" mean here?

| Term | Meaning in this project |
|---|---|
| **Normal** (`1_normal`) | Each page is used as **one whole image**. The full page is padded with white to a square and shrunk to 224 × 224 pixels (the size the image network expects). One page → one image → one feature vector → one prediction. |
| **Patched** (`2_patched`) | Each full-resolution page is **cut into small 224 × 224 squares ("patches")** that contain handwriting (about 20 per page, 3,974 patches in total). Each patch is described and classified, and the page's writer is decided by combining (*voting*) the predictions of its patches. |
| **Meta Model** (`3_meta_model`) | A **two-level** system. A first model (the *base model*) predicts the writer; a second model (the *meta model*) learns from the base model's predictions and makes the final decision. The data is split in a specific way (Training 1 / Testing 1 / Training 2 / Testing 2) defined by the faculty's scheme. |

---

# Part 2 – Technical concepts from scratch

Each concept below gives: full form → simple definition → why it is used → how it works → where it is used in
this project → a small example.

## 2.1 Machine learning, data and labels

- **Machine Learning (ML)**: teaching a computer to make decisions from examples instead of hand-written
  rules. *Here:* the computer learns writers' styles from labelled pages.
- **Sample**: one item the model sees. *Here:* one page image (normal) or one patch (patched).
- **Label / class**: the correct answer for a sample. *Here:* the writer (A … AN). There are 40 classes.
- **Encoded label**: the same label as a number (A → 0, AA → 1, … ) because algorithms work with numbers.
  The **Class Labels** sheet in every workbook lists this mapping.
- **Classification**: predicting which class a sample belongs to. This is a *40-class classification* problem.

## 2.2 Training, testing and the train–test split

- **Training set**: samples (with labels) the model learns from.
- **Test set**: samples kept aside and only used at the end to measure performance on unseen data.
- **Train–test split 80:20**: 80% of the data for training, 20% for testing. *Here:* 160 pages train, 40 test.
- **Stratified split**: the split keeps every class represented in the same proportion. *Here:* every writer has
  4 training pages and 1 test page.
- **Split by page (grouped split)**: in the patched data, all patches of a page go to the same side (all train or
  all test). This prevents *leakage* (below).
- **Data leakage**: information from the test set accidentally influencing training, which makes results look
  better than they really are. *Example:* if patches from the same page were in both train and test, the model
  could recognise "this page's paper and lighting" instead of the writer.
- **Random state / seed (42)**: a fixed starting number for random choices so results are reproducible.

## 2.3 Images, pixels and preprocessing

- **Pixel**: one dot of an image. 224 × 224 means 224 dots wide and 224 tall.
- **RGB**: Red-Green-Blue, the three colour channels of each pixel.
- **Preprocessing**: preparing images before use. *Normal:* pad the page to a white square and resize to
  224 × 224. *Patched:* cut 224 × 224 squares from the full-resolution page.
- **Normalisation (ImageNet mean/std)**: subtract the average colour and divide by the spread used when the CNN
  was trained, so pixel values are on the scale the network expects.

## 2.4 Neural networks and CNNs

- **Neural network**: a model made of layers of simple calculation units ("neurons") connected by adjustable
  numbers called *weights*. Data flows layer by layer; each layer transforms the numbers.
- **CNN – Convolutional Neural Network**: a neural network designed for images. Early layers detect edges and
  strokes; deeper layers detect shapes and textures.
- **Pre-trained model / ImageNet**: a CNN already trained on *ImageNet*, a collection of about 1.2 million
  photos in 1,000 categories (dogs, cars, …). It already "knows" how to describe visual patterns.
- **Transfer learning**: reusing such a pre-trained network for a new task (here, handwriting) instead of
  training from zero, which would need far more data than 200 pages.
- **Feature extraction**: running an image through the network and taking the numbers from an internal layer as
  its description (a **feature vector**). *Example:* AlexNet turns one 224 × 224 image into 4,096 numbers.
- **Layer names used in the files**:
  - **FC – Fully Connected layer**: every input number connects to every output number.
    AlexNet and VGG16 have FC6, FC7 and FC8. FC8 is the final 1,000-class output.
  - **FC7**: the second-to-last layer; its 4,096 outputs are a rich general-purpose description of the image.
  - **ReLU – Rectified Linear Unit**: a function that turns negative numbers into 0 (ReLU(x) = max(0, x)).
    **"No ReLU"** means the FC7 values are taken *before* this step, so negative values are kept.
  - **Global average pooling (global avg-pool)**: averaging each feature map into a single number; used by
    ResNet50, MobileNetV2 and EfficientNet-B0 to produce their feature vectors.
- **The five CNNs used** (all pre-trained on ImageNet):

| CNN | Full name / meaning | Feature vector used | Length |
|---|---|---|---|
| AlexNet | Network by Alex Krizhevsky (2012), 5 convolution + 3 FC layers | FC7, no ReLU | 4,096 |
| VGG16 | Visual Geometry Group (Oxford) network, 16 layers | FC7, no ReLU | 4,096 |
| ResNet50 | Residual Network, 50 layers with "shortcut" connections | global avg-pool | 2,048 |
| MobileNetV2 | Lightweight network designed for phones, version 2 | global avg-pool | 1,280 |
| EfficientNet-B0 | Network family scaled for efficiency, smallest version B0 | global avg-pool | 1,280 |

## 2.5 Making numbers comparable and smaller: scaling and PCA

- **StandardScaler (standardisation)**: for each feature, subtract its mean and divide by its standard
  deviation, so every feature has mean 0 and spread 1. *Why:* many classifiers behave badly if one feature is
  in the thousands and another in the hundredths. *Example:* values 2, 4, 6 (mean 4, std 1.63) become
  −1.22, 0, +1.22.
- **PCA – Principal Component Analysis**: compresses many correlated numbers into fewer new numbers
  ("components") that keep most of the variation. *Why:* 4,096 features with only 160 training pages makes it
  easy to memorise; fewer features reduce this risk and speed things up.
  - "**PCA 95%**" = keep as many components as needed to retain 95% of the variance.
  - "**pca__n_components=64**" (in the hyperparameter columns) = keep exactly 64 components; a value like
    **0.8** means "keep 80% of the variance".
  - **Randomized PCA**: a fast approximate PCA used on the larger patch data.
- **Pipeline**: Scaler → PCA → Classifier packed together, so the scaler and PCA are learned **only from the
  training part** each time (avoids leakage).

## 2.6 Classifiers (the 17 decision-making algorithms)

A **classifier** takes a feature vector and outputs a class (and usually a probability per class).

| # | Classifier | Full form / family | How it works (simple) | Tiny example |
|---|---|---|---|---|
| 1 | **Logistic Regression (LR)** | Linear model | Computes a weighted sum of features for each writer and turns the 40 sums into probabilities (softmax). The writer with the highest probability wins. **C** controls how strongly weights are kept small (smaller C = stronger *regularisation*). | Sums 2.0, 0.5, 0.1 → probabilities 0.73, 0.16, 0.11 → writer 1 |
| 2 | **Perceptron** | Linear model | Oldest neural model: adds weighted features; if a sample is misclassified, nudges the weights. No probabilities (scores are converted with softmax in this project). | Like LR without probabilities |
| 3 | **LDA** | Linear Discriminant Analysis | Assumes each writer's points form a cloud with the same shape; finds directions that best separate the clouds. **shrinkage** stabilises it with few samples. | Draws boundaries halfway between writer clouds |
| 4 | **KNN** | K-Nearest Neighbours | Finds the K training samples closest to the new one and takes a vote. **n_neighbors** = K; **metric** = how distance is measured (euclidean, cosine, manhattan). | K=3, neighbours A, A, M → predict A |
| 5 | **Decision Tree** | Tree-based | Asks a chain of yes/no questions on features ("feature 12 > 0.3?") until it reaches a writer. **max_depth** limits the number of questions. | 3 questions → leaf "writer K" |
| 6 | **Extra Trees** | Extremely Randomized Trees (ensemble) | Many trees, each built with random split points; their votes are averaged. | 200 trees vote; most say "B" |
| 7 | **Random Forest** | Bagging ensemble of trees | Many trees, each trained on a random sample of the data and features; majority/average vote. | Like Extra Trees, splits chosen more carefully |
| 8 | **XGBoost** | eXtreme Gradient Boosting | Builds trees one after another, each correcting the previous trees' errors. Ran on the GPU. | Tree 2 fixes what tree 1 got wrong |
| 9 | **CatBoost** | Categorical Boosting (Yandex) | Gradient boosting with symmetric trees; ran on the GPU. | Same idea as XGBoost |
| 10 | **AdaBoost** | Adaptive Boosting | Trains many small trees; after each, gives more weight to samples that were misclassified. | Hard samples get more attention |
| 11 | **Gradient Boosting** | Here: scikit-learn's **HistGradientBoosting** (patched and meta runs); scikit-learn GradientBoosting in `1_normal` | Boosting that bins feature values into histograms for speed. | Same idea as XGBoost |
| 12 | **LightGBM** | Light Gradient Boosting Machine (Microsoft) | Fast boosting that grows trees leaf by leaf. **num_leaves**, **min_child_samples** control size. | Same idea, different tree growth |
| 13 | **Voting** | Soft voting ensemble | Averages the probabilities of 4 models: LR + LDA + SVM + Extra Trees. | (0.6+0.4+0.5+0.7)/4 = 0.55 for writer A |
| 14 | **Stacking** | Stacked generalisation | The same 4 models make predictions; a final Logistic Regression learns how to combine them. | LR learns "trust LDA more than ET" |
| 15 | **SVM** | Support Vector Machine | Finds the boundary with the widest gap (margin) between classes; **kernel** = linear or rbf (curved); **C** = margin softness; **gamma** = how local the rbf curve is. | Widest "street" between writers |
| 16 | **Naive Bayes** | Gaussian Naive Bayes | Uses probability rules, assuming each feature follows a bell curve per writer and features are independent. **var_smoothing** adds a little variance for stability. | Multiplies per-feature likelihoods |
| 17 | **Neural Network (MLP)** | Multi-Layer Perceptron | A small neural network: input → hidden layer(s) → 40 outputs. **hidden_layer_sizes** e.g. (128,) = one hidden layer of 128 neurons; **alpha** = weight penalty. | 64 numbers → 128 neurons → 40 scores |

**Category** column values in the files (e.g. *Linear*, *Distance-Based*, *Tree-Based*, *Ensemble (Bagging)*,
*Ensemble (Gradient Boosting, GPU)*, *Kernel-Based*, *Probabilistic*, *Neural Network*) are simply the family
each classifier belongs to, as listed above. "GPU" means it was trained on the graphics card for speed.

## 2.7 Hyperparameters and tuning strategies

- **Parameter**: a number the model learns from data (e.g. LR weights).
- **Hyperparameter**: a setting chosen *before* training (e.g. LR's C, KNN's K, tree depth, PCA size).
- **Tuning / hyperparameter search**: trying many hyperparameter settings and keeping the best. The four
  "tuning strategies" in the files:

| Tuning Strategy | What it does | In this project |
|---|---|---|
| **Default** | No search: the library's default settings (with Scaler + PCA in front). | Baseline row for every classifier |
| **Grid Search** | Tries **every** combination of a fixed list. *Example:* C ∈ {0.001, 0.01, 0.1, 1} × PCA ∈ {64, 128} = 8 settings. | Exhaustive but limited |
| **Random Search** | Tries **N random** settings from ranges (N = 20, fewer for slow models). | Covers wide ranges cheaply |
| **Bayesian Optimization** | Uses earlier results to choose promising next settings. This project uses **Optuna's TPE (Tree-structured Parzen Estimator)** with the same ranges and trial count as Random Search. | "Smart" search |

- **Inner CV (inner cross-validation)**: during the search, each candidate setting is scored by cross-validation
  **inside the training set only** (never touching the test set).
- **Overfitting-aware selection (Selection Score)**: the project does not simply pick the highest validation
  accuracy. Its rule (`fit_score` in the code):
  - **gap = inner train accuracy − inner validation accuracy**
  - if gap ≤ **0.15** → score = validation accuracy − 0.01 × gap (small tie-breaker)
  - otherwise → score = validation accuracy − (gap − 0.15) − 1 (pushes it below every setting that met the target)
  - *Example:* val 0.55, train 0.65 → gap 0.10 → score 0.549. Val 0.60, train 0.90 → gap 0.30 → score
    0.60 − 0.15 − 1 = −0.55. The first setting is chosen even though its validation accuracy is lower, because
    it does not overfit.

## 2.8 Cross-validation (CV)

- **Cross-validation**: split data into *k* parts ("folds"); train on k−1 parts, test on the remaining one;
  repeat so each part is tested once; report the average (mean) and spread (standard deviation, std).
  *Example (5-fold):* fold accuracies 0.50, 0.55, 0.45, 0.60, 0.40 → mean 0.50, std ≈ 0.07.
- **K-Fold CV**: plain random folds.
- **Stratified K-Fold (SKF)**: each fold keeps every writer's proportion.
- **Group K-Fold (GKF)**: folds respect groups (here: pages), so all patches of a page stay in one fold.
- **Stratified Group K-Fold (SGKF)**: both, i.e. grouped by page and balanced by writer.
- **CV train accuracy**: accuracy on the training folds (how well it fits what it saw).
- **CV validation accuracy**: accuracy on the held-out fold (how well it generalises).
- **"+/-"** in text columns: "mean +/- standard deviation" across the folds.
- **Out-of-fold (OOF) predictions**: predictions for each sample made by a model that did **not** see that
  sample during training (obtained by cross-validation). Used by the FIXED META variant.

## 2.9 Overfitting, underfitting and the "gap"

- **Overfitting**: the model memorises the training data (very high training accuracy) but performs much worse
  on new data. *Example:* training 1.00, test 0.40.
- **Underfitting**: the model is too simple or too restricted to learn even the training data. *Example:*
  training 0.30, test 0.25.
- **Good fit**: training and test accuracy are both reasonably high and close.
- **Gap** = training accuracy − test (or validation) accuracy. The project's fixed rules:

| Label | Rule used in every workbook |
|---|---|
| **Overfitting Risk = HIGH** | worst gap > **0.20** |
| **Overfitting Risk = MODERATE** | 0.10 < worst gap ≤ 0.20 |
| **Overfitting Risk = LOW** | worst gap ≤ 0.10 |
| **Fit Status = OVERFITTING** | worst gap > 0.20 |
| **Fit Status = UNDERFITTING** | not overfitting, and training accuracy < **0.50** |
| **Fit Status = GOOD FIT (moderate gap)** | not the above, and 0.10 < worst gap ≤ 0.20 |
| **Fit Status = GOOD FIT** | not the above, and worst gap ≤ 0.10 |

"Worst gap" = the larger of (train − test gap) and (CV train − CV validation gap). In the meta-model files it is
the larger of (meta train − meta test gap) and (meta inner-CV gap).

- **Regularisation**: techniques that stop a model from memorising, e.g. smaller C, shallower trees, larger
  leaves, fewer PCA components, **L1/L2 penalties** (below).

## 2.10 Evaluation metrics (with formulas)

Suppose the test set has 40 pages and the model gets 38 right.

- **Accuracy** = correct / total = 38 / 40 = **0.95** (95%). Range 0–1; chance level with 40 writers is
  1/40 = **0.025**.
- **Error** = 1 − accuracy = 0.05.
- **Confusion matrix**: a 40 × 40 table; row = true writer, column = predicted writer, each cell counts
  samples. Correct predictions sit on the diagonal. *Example:* row "A", column "AE" = 3 means 3 of writer A's
  test samples were wrongly predicted as AE.
- For one writer (class), counting **TP** (true positives: correctly predicted as this writer), **FP** (false
  positives: other writers predicted as this writer), **FN** (false negatives: this writer predicted as
  someone else):
  - **Precision** = TP / (TP + FP): "when the model says writer X, how often is it right?"
  - **Recall** = TP / (TP + FN): "of writer X's samples, how many did it find?"
  - **F1-score** = 2 × Precision × Recall / (Precision + Recall): balance of the two.
  - *Example:* TP = 8, FP = 2, FN = 4 → precision 0.80, recall 0.667, F1 = 2×0.8×0.667/1.467 ≈ 0.727.
- **Macro average** ("(Macro)" in column names): compute the metric for each of the 40 writers separately,
  then take the plain average, so every writer counts equally.
- **ROC – Receiver Operating Characteristic curve**: plots the true positive rate against the false positive
  rate as the decision threshold on a probability is moved.
- **AUC – Area Under the (ROC) Curve**: a single number 0–1 summarising the ROC curve: the probability that a
  randomly chosen sample of writer X gets a higher X-score than a random sample of another writer. 0.5 = random
  guessing, 1.0 = perfect ranking.
- **OvR – One-vs-Rest**: for 40 classes, AUC is computed for "writer X vs. everyone else", for each writer.
  "Macro OvR" = average of those 40 AUCs.
  *Why AUC can be high while accuracy is moderate:* the right writer can be ranked 2nd or 3rd (good
  ranking → high AUC) without being ranked 1st (no accuracy credit).
- **Loss (cross-entropy)**: the training objective of the fine-tuned network. For one sample, loss =
  −log(probability given to the correct writer). *Example:* probability 0.9 → loss 0.105; probability 0.1 →
  loss 2.303. Lower is better.
- **Softmax**: turns raw scores into probabilities that sum to 1: pᵢ = e^(sᵢ) / Σ e^(sⱼ).

## 2.11 Page-level voting (patched data)

A page has ~20 patches. Each patch gets 40 probabilities. The page's probability for each writer is the
**average over its patches**; the writer with the highest average wins.

*Example (3 patches, 2 writers shown):* writer A probabilities 0.6, 0.3, 0.7 → mean 0.533; writer B 0.2, 0.5,
0.1 → mean 0.267 → page predicted **A**, even though patch 2 alone preferred B.

- **Patch level** = scoring each 224 × 224 patch on its own.
- **Page level** = scoring the page decision after voting (the real task: "who wrote this page?").

## 2.12 Fine-tuning concepts (2_patched AlexNet fine-tuning)

- **Fine-tuning**: adapting a pre-trained network to the new task by training some of its weights. Here only the
  **last layer** is replaced (4,096 → 40 writers) and trained; everything before it is **frozen** (kept
  unchanged).
- **Epoch**: one full pass over the training data. **Best epoch** = the epoch count chosen on validation pages.
- **Adam**: a popular optimiser (the method that adjusts the weights), learning rate 0.001, batch size 128.
- **L1 / L2 regularisation (penalty)**: add λ × Σ|w| (L1) or λ × Σw² (L2) to the loss to keep weights small.
  **λ (lambda)** = penalty strength. **none** = no penalty.
- **Data augmentation**: creating slightly altered copies of training images (small rotation ±5°, shift 6%,
  zoom 0.9–1.1, shear, brightness/contrast changes, blur) so the model sees more variety. 10 copies per patch.
- **Validation pages**: one page per writer taken out of the *training* pages to choose λ and epochs; the test
  pages are never used for these choices.

## 2.13 Meta model concepts (3_meta_model)

- **Base model**: the first-level classifier trained on image features.
- **Meta model** (also called *blending*): a second-level classifier (here **StandardScaler + Logistic
  Regression**) whose inputs are the base model's **40 class probabilities**, not the image features.
- **Meta features**: those 40 probabilities. For patched data they are averaged over the page's patches, so each
  page gives one meta sample.
- **Split names** (all counts are pages):

```
200 pages ──┬── Training 1 (160) ──┬── Training 2 (128)  → base model learns here
            │                      └── Testing 2  (32)   → final meta-model test
            └── Testing 1  (40)
Meta training set = base predictions on Training 2 (128) + Testing 1 (40) = 168 pages
Meta test set     = base predictions on Testing 2 (32 pages)
```

- **OLD**: a single model trained on Training 1 (160) and tested on Testing 1 (40), included in the file as a
  reference.
- **BASE**: the base model alone, trained on Training 2 (128) and tested on Testing 2 (32).
- **META** (the code calls it the *FACULTY* variant): the meta model's Training 2 inputs are the base model's
  predictions **on the same pages it was trained on**. These predictions are over-confident.
- **FIXED META**: the meta model's Training 2 inputs are **out-of-fold** predictions (3-fold cross-validation
  inside Training 2, grouped by page). The Testing 1 and Testing 2 inputs are identical in both variants.
- **Repeats / draws**: Training 2 / Testing 2 is redrawn several times with different random seeds (5 times for
  `normal`, 3 times for the patched runs) and the mean ± std of Testing 2 accuracy is reported.

---

# Part 3 – The complete pipeline, step by step

The project runs in this order. Each step lists: what happens, why, input, processing, output, associated
files/columns, connection to the next step, and tools.

### Step 1 – Collect the raw handwriting pages
1. **What:** 200 photographed/scanned pages from 40 writers (5 each) are stored as `dataset/done/<writer>/page_N.jpg`.
2. **Why:** the system needs examples with known writers.
3. **Input:** physical handwritten pages.
4. **Processing:** photographing/scanning; folders named by writer.
5. **Output:** 200 JPEG images with writer labels (A … AN).
6. **Excel link:** *Class Labels* sheet (writer list); *Train-Test Split* / *Data Split* sheets (page names).
7. **Next:** the images are preprocessed in two different ways (Step 2a normal, Step 2b patched).
8. **Tools:** camera/scanner, folders.

### Step 2a – Normal preprocessing (`1_normal`)
1. **What:** each page is padded with white to a square, then resized to 224 × 224.
2. **Why:** the CNN needs a fixed 224 × 224 input; padding avoids squashing the letters.
3. **Input:** 200 page images.
4. **Processing:** pad to square → resize → convert to numbers → ImageNet normalisation.
5. **Output:** 200 images of 224 × 224 (saved in `1_normal/processed_images`).
6. **Excel link:** *Dataset Info* → "Total Samples 200", "Samples/Class 5".
7. **Next:** Step 3 (feature extraction).
8. **Tools:** Python, Pillow, torchvision transforms (`1_normal/code/preprocess.py`).

### Step 2b – Patch extraction (`2_patched`)
1. **What:** each full-resolution page is cut into non-overlapping 224 × 224 squares; the 20 squares with the
   most handwriting are kept.
2. **Why:** keeps the strokes at their real size and creates many more samples per writer.
3. **Input:** 200 page images.
4. **Processing:** skip a 3% border; mark dark pixels (grey level < 150) as ink; remove long horizontal runs
   (≥ 61 pixels = printed ruled lines); measure the ink share of each square; keep squares with ≥ 1% ink, at
   most 20 per page.
5. **Output:** 3,974 patches (14–20 per page) in `2_patched/processed_patches`, and the index file
   `2_patched/features/alexnet_patch_index.csv` (Page, Writer, Patch, Left, Top, Ink Ratio).
6. **Excel link:** *Dataset Info* → "Samples 3974", "Patches per page 14-20"; *Train-Test Split* → "Patches".
7. **Next:** Step 3.
8. **Tools:** Pillow, NumPy, SciPy morphology (`2_patched/code/extract_alexnet_patches.py`).

### Step 3 – Feature extraction with pre-trained CNNs
1. **What:** every image (normal) or patch (patched) is passed through a pre-trained CNN and described by a
   feature vector.
2. **Why:** raw pixels are too many and too unstructured; CNN features capture shapes and strokes.
3. **Input:** 224 × 224 images/patches.
4. **Processing:** AlexNet FC7 (4,096 numbers, before ReLU) for normal pages and for patches; VGG16 FC7
   (4,096), ResNet50 (2,048), MobileNetV2 (1,280) and EfficientNet-B0 (1,280) for the same patches, in the same
   row order.
5. **Output:** feature tables: `1_normal/features/alexnet_features_no_relu.npy/.csv` (200 × 4,096) and
   `2_patched/features/<cnn>_patch_features.npy/.csv` (3,974 × D).
6. **Excel link:** *Dataset Info* → "Feature File", "Original Dims".
7. **Next:** Step 4 (split).
8. **Tools:** PyTorch, torchvision (`extract_alexnet_no_relu.py`, `extract_alexnet_patches.py`,
   `extract_vgg16_patches.py`, `extract_mobilenet_patches.py`, `extract_cnn_patches.py`).

### Step 4 – Train/test split
1. **What:** decide which pages are for training and which for testing.
2. **Why:** a fair test needs unseen pages.
3. **Input:** labels (and page names for patches).
4. **Processing:** *Normal:* stratified 80:20 split of the 200 images (seed 42). *Patched:* for each writer one
   random page is the test page (seed 42); all of its patches go to test.
5. **Output:** 160 training pages / 40 test pages (patched: 3,176 / 798 patches).
6. **Excel link:** *Train-Test Split* sheet (patched files), *Dataset Info* → "Train Size", "Test Size", "Split".
7. **Next:** Step 5.
8. **Tools:** scikit-learn `train_test_split`, NumPy random generator.

### Step 5 – Scaling and dimensionality reduction (inside each model)
1. **What:** StandardScaler then PCA, fitted on the training part only.
2. **Why:** comparable feature scales; fewer features reduce memorisation.
3. **Input:** training features.
4. **Processing:** standardise; PCA to 95% variance (normal default), or 64/128 components (patched default
   128), or the size chosen by tuning.
5. **Output:** compact features fed to the classifier.
6. **Excel link:** *Best Hyperparameters* → "pca__n_components=…"; *Dataset Info* → "PCA", "Scaler",
   "Leakage Control".
7. **Next:** Step 6.
8. **Tools:** scikit-learn `StandardScaler`, `PCA`, `Pipeline`.

### Step 6 – Train 17 classifiers × 4 tuning strategies (`1_normal`, `2_patched`)
1. **What:** each classifier is trained with Default settings and tuned by Grid, Random and Bayesian search.
2. **Why:** different algorithms and settings behave differently; the project measures all of them.
3. **Input:** training features + labels.
4. **Processing:** for each search, each candidate is scored by inner CV (normal: Stratified 4-fold;
   patched: Stratified Group 4-fold on training pages) and selected with the overfitting-aware Selection Score;
   the chosen setting is retrained on all training data.
5. **Output:** 17 × 4 = 68 trained models per workbook.
6. **Excel link:** *Search Logs* (every candidate); *All Results* → Tuning, Best Hyperparameters, Inner CV
   columns.
7. **Next:** Step 7 (evaluation).
8. **Tools:** scikit-learn, XGBoost, CatBoost, LightGBM, Optuna.

### Step 7 – Evaluate each trained model
1. **What:** measure accuracy and other metrics on training, test and cross-validation data.
2. **Why:** shows how good each model is and whether it overfits or underfits.
3. **Input:** trained models, test data, all data for CV.
4. **Processing:** training/test accuracy, precision, recall, F1, ROC-AUC, confusion matrix; K-Fold and
   Stratified K-Fold (normal) or Group / Stratified Group K-Fold (patched) with train and validation accuracy;
   gaps; Overfitting Risk and Fit Status. Patched: everything at patch level and, after voting, at page level.
5. **Output:** one row of metrics per model.
6. **Excel link:** *All Results*, *Tuning - …* sheets, *CM - …* sheets.
7. **Next:** Step 8 (ranking).
8. **Tools:** scikit-learn metrics, joblib.

### Step 8 – Rank and summarise (`1_normal`, `2_patched`)
1. **What:** pick one row per classifier and order the classifiers.
2. **Why:** gives a readable summary.
3. **Input:** All Results.
4. **Processing:** for each classifier choose the tuning row with no HIGH overfitting first, then highest
   (Stratified [Group]) K-Fold accuracy, then test accuracy; rank the chosen rows the same way.
5. **Output:** 17 ranked rows.
6. **Excel link:** *Best per Classifier*, *Overfitting Check*.
7. **Next:** the results feed the presentation/report; the same features feed `3_meta_model` (Step 10).
8. **Tools:** pandas, openpyxl.

### Step 9 – AlexNet fine-tuning (`2_patched/results/alexnet_finetune_results.xlsx`)
1. **What:** instead of a separate classifier, AlexNet's last layer is replaced (4,096 → 40) and trained on the
   patches; four variants: no regularisation/no augmentation, augmentation only, L2 + augmentation,
   L1 + augmentation.
2. **Why:** tests transfer learning with regularisation and augmentation.
3. **Input:** patches (clean + 10 augmented copies each), the same train/test pages as Step 4.
4. **Processing:** for each variant and each λ, train up to 60 epochs on the training pages minus one
   validation page per writer; pick λ and the epoch with the best selection score; retrain on all 160 training
   pages; evaluate (patch, page, GKF, SGKF).
5. **Output:** 4 trained output layers (`2_patched/models/*.pt`) and the workbook.
6. **Excel link:** *Summary*, *All Metrics*, *Validation Search*, *Epoch Curves*, CM sheets, *Model Info*.
7. **Next:** the fine-tuned model is reused as a base model in `3_meta_model/patched_alexnet_finetune`.
8. **Tools:** PyTorch (Adam, cross-entropy), torchvision.

### Step 10 – Base model + meta model (`3_meta_model`)
1. **What:** the faculty's two-level scheme, run on normal AlexNet features, on patch features from each CNN,
   and with the fine-tuned AlexNet.
2. **Why:** to measure whether learning from a base model's predictions helps.
3. **Input:** features from Step 3 (or the fine-tuned AlexNet), split into Training 1/Testing 1/Training 2/
   Testing 2.
4. **Processing:** (a) OLD: train on Training 1 → test on Testing 1. (b) BASE: train on Training 2 → predict
   Training 2, Testing 1, Testing 2 (page-averaged probabilities). (c) META: meta LR trained on in-sample
   Training 2 predictions + Testing 1 predictions → tested on Testing 2. (d) FIXED META: same, but Training 2
   predictions are out-of-fold. (e) Meta inner CV (Stratified 4-fold on the 168 meta samples). (f) Repeat the
   Training 2/Testing 2 draw 5 or 3 times.
5. **Output:** one row per base model with OLD, BASE, META and FIXED META metrics.
6. **Excel link:** *Summary*, *All Metrics*, *Data Split*, *Split Sizes*, *CM FAC/FIX* sheets.
7. **Next:** final results for the report/presentation.
8. **Tools:** scikit-learn (Logistic Regression, StratifiedGroupKFold), the same 17 classifiers as base models.

---

# Part 4 – The three folders, one at a time

## 4.1 `1_normal`

- **Contains:** `code/` (preprocess, AlexNet extraction, classifier pipeline), `features/` (200 × 4,096 AlexNet
  features), `processed_images/` (the 200 padded 224 × 224 pages), `results/ml_classifiers_results.xlsx`.
- **What happens to the data:** each whole page → one 224 × 224 image → one 4,096-number AlexNet FC7 vector →
  Scaler + PCA → classifier → predicted writer.
- **Models/techniques:** AlexNet (feature extractor), 17 classifiers, 4 tuning strategies, Stratified 80:20 split,
  K-Fold and Stratified K-Fold CV, overfitting-aware selection.
- **Output:** one workbook with all metrics for 17 classifiers × 4 tunings.
- **Place in the project:** the "whole page as one image" route; its features are also reused by
  `3_meta_model/normal`.

## 4.2 `2_patched`

- **Contains:** `code/` (patch extraction, five CNN extractors, patch classifier pipeline, AlexNet fine-tuning),
  `features/` (patch features for 5 CNNs + patch index/labels/page groups), `processed_patches/` (3,974 patch
  images), `models/` (4 fine-tuned output layers), `results/` (6 workbooks).
- **What happens to the data:** each page → ~20 handwriting patches → each patch → CNN features → Scaler +
  PCA → classifier → per-patch probabilities → page vote → predicted writer. Separately, AlexNet's last layer is
  fine-tuned directly on the patches.
- **Models/techniques:** AlexNet, VGG16, ResNet50, MobileNetV2, EfficientNet-B0 feature extractors; 17
  classifiers × 4 tunings; page-grouped split and CV (GKF, SGKF); page voting; fine-tuning with L1/L2 and
  augmentation.
- **Outputs:** five classifier workbooks (one per CNN) and one fine-tuning workbook.
- **Place in the project:** the "patch + vote" route; its features and fine-tuned model are reused by
  `3_meta_model`.

## 4.3 `3_meta_model`

- **Contains:** `code/` (meta pipeline, fine-tuned meta pipeline, CSV exporter) and one sub-folder per run:
  `normal`, `patched` (AlexNet patches), `patched_vgg16`, `patched_resnet50`, `patched_mobilenet`,
  `patched_efficientnet`, `patched_alexnet_finetune`, each with `results/` (one workbook) and `features/` (the
  meta-model inputs).
- **What happens to the data:** the features from `1_normal` or `2_patched` (or the fine-tuned AlexNet) are split
  into Training 1/Testing 1/Training 2/Testing 2; a base model predicts writer probabilities; a meta Logistic
  Regression learns from those probabilities in two variants (META and FIXED META).
- **Models/techniques:** 17 base classifiers with default settings (or the fine-tuned AlexNet), StandardScaler +
  Logistic Regression meta model, out-of-fold predictions, repeated random draws, meta inner CV.
- **Outputs:** seven workbooks, one per run.
- **Place in the project:** the second-level (stacked) stage built on top of the features from the first two
  folders.

---

# Part 5 – Every Excel file, sheet and column

There are **14 workbooks** (1 in `1_normal`, 6 in `2_patched`, 7 in `3_meta_model`). Several share an identical layout (same sheets, same columns, different data
source). For those, each file gets its own section (what it is, why it exists, how it connects, its own
example values), and the column tables are given once per layout, **stated explicitly to apply to every file of
that layout**. No column is skipped.

| Layout | Files |
|---|---|
| **A** – normal classifier results | `1_normal/results/ml_classifiers_results.xlsx` |
| **B** – patch classifier results | `2_patched/results/ml_classifiers_patch_results_alexnet.xlsx`, `…_vgg16.xlsx`, `…_resnet50.xlsx`, `…_mobilenet.xlsx`, `…_efficientnet.xlsx` |
| **C** – AlexNet fine-tuning | `2_patched/results/alexnet_finetune_results.xlsx` |
| **D** – meta model (17 base classifiers) | `3_meta_model/normal/…`, `patched/…`, `patched_vgg16/…`, `patched_resnet50/…`, `patched_mobilenet/…`, `patched_efficientnet/…` (`ml_meta_model_<run>_results.xlsx`) |
| **E** – meta model with fine-tuned AlexNet | `3_meta_model/patched_alexnet_finetune/results/ml_meta_model_patched_alexnet_finetune_results.xlsx` |

> **General reading rules for all files.** Accuracies and similar metrics are fractions from 0 to 1
> (0.95 = 95%), rounded to 4 decimals. Chance level for 40 writers is 0.025. Gaps are differences of two
> accuracies (can be slightly negative when the test score happens to beat the training score). Times are in
> seconds.

---

## 5.1 Layout A – `1_normal/results/ml_classifiers_results.xlsx`

**What it represents:** results of 17 classifiers × 4 tuning strategies trained on AlexNet FC7 features of the
200 **whole-page** images (160 train / 40 test).
**Why it is used:** it is the evaluation record of the normal route: how accurate each classifier is and whether
it overfits.
**What it contains (29 sheets):** Best per Classifier, Overfitting Check, All Results, 6 × "Tuning - …", Search
Logs, 17 × "CM - <classifier>", Dataset Info, Class Labels.
**Connections:** input = `1_normal/features/alexnet_features_no_relu.npy` (Step 3); produced by
`1_normal/code/ml_classifiers_pipeline.py` (Steps 4–8); the same features and the same Training 1/Testing 1
split are reused by `3_meta_model/normal`.

**Reading this file's own numbers:** All Results has 68 rows (17 classifiers × 4 tunings). Search Logs has 1,094
rows (Grid 414, Random 340, Bayesian 340). In Best per Classifier, rank 1 is *Stacking* (Random Search) with
training accuracy 0.5312, test accuracy 0.35 (14 of 40 test pages), Fit Status *GOOD FIT (moderate gap)*;
rank 2 is *Logistic Regression* (Grid Search) with training 0.4688, test 0.40, *UNDERFITTING* (training accuracy
below 0.50).

### Sheet "All Results" (68 rows: one per classifier × tuning) and "Best per Classifier" (17 rows)

"Best per Classifier" has **exactly the same 26 columns plus `Rank` at the start**; it keeps one row per
classifier (the chosen tuning) and orders them.

| Column Name | Full Form | Meaning | What It Does | Why It Is Needed | Example |
|---|---|---|---|---|---|
| Rank *(Best per Classifier only)* | Rank | Position after sorting | Orders classifiers: no HIGH overfitting first, then Stratified K-Fold Mean, then Test Accuracy (highest first) | Quick summary order | 1 = Stacking |
| Classifier Name | – | Which algorithm | Identifies the model | Each row is one model | Logistic Regression |
| Category | Algorithm family | Linear, Tree-Based, Ensemble… | Groups similar algorithms | Easier interpretation | Linear |
| Tuning | Tuning strategy | Default / Grid Search / Random Search / Bayesian Optimization | Says how the hyperparameters were chosen | Same classifier tuned 4 ways | Grid Search |
| Best Hyperparameters | – | Settings the search chose; "default" for Default rows | Documents the exact model | Reproducibility | C=0.0001, pca__n_components=0.8 |
| Inner CV Train Acc | Inner cross-validation training accuracy | Mean accuracy on the training folds of the tuning CV (Stratified 4-fold inside the 160 training pages) for the chosen setting; empty for Default | Shows how well the setting fits during tuning | Part of the overfitting-aware choice | 0.4396 |
| Inner CV Val Acc (Search) | Inner cross-validation validation accuracy | Mean accuracy on the held-out folds of the tuning CV; "N/A" for Default | The score the search tried to maximise | Estimates generalisation without touching the test set | 0.2625 |
| Training Accuracy * | Training accuracy | Accuracy on the 160 training pages after final training | Measures fit to seen data | Needed for the gap and underfitting check (\* = key metric) | 1.0000 (Default LR) |
| Training Error | – | 1 − Training Accuracy | Same information as an error rate | Some reports use error | 0.0000 |
| Test Accuracy | – | Accuracy on the 40 unseen test pages | Main real-world performance | The headline result | 0.575 (Default LR) |
| Test Error | – | 1 − Test Accuracy | Error rate on test | – | 0.425 |
| Precision (Macro) | Macro-averaged precision | Average over writers of TP/(TP+FP) on the test set | How trustworthy each predicted writer is | Detects models that over-predict some writers | 0.4792 |
| Recall (Macro) | Macro-averaged recall | Average over writers of TP/(TP+FN) | How many of each writer's pages are found | With 1 test page per writer, equals Test Accuracy | 0.575 |
| F1-Score (Macro) | Macro F1 | Average over writers of 2PR/(P+R) | Balance of precision and recall | Single balanced score | 0.5083 |
| ROC-AUC (Macro OvR) | Receiver Operating Characteristic – Area Under Curve, macro one-vs-rest | Average AUC of "writer X vs rest" on test pages | Measures ranking quality of the probabilities (0.5 = random, 1 = perfect) | Credits a correct writer ranked near the top | 0.9436 |
| Confusion Matrix (Correct/Total) | – | Number of correct test predictions / test size (the confusion-matrix diagonal) | Accuracy as a count | Easy to read | 23/40 |
| K-Fold CV (5) | 5-fold cross-validation | "mean +/- std" of validation accuracy over 5 plain folds of all 200 pages | Second, larger estimate of performance | Less dependent on one test split | 0.4150 +/- 0.0624 |
| K-Fold Mean | – | The mean part of the previous column | Numeric version | Sorting/filtering | 0.415 |
| Stratified K-Fold CV (5) * | Stratified 5-fold CV | "mean +/- std" over 5 folds that keep 1 page per writer per fold | Main CV estimate (\* = key metric, used for ranking) | Balanced folds | 0.5050 +/- 0.0640 |
| Stratified K-Fold Mean | – | Mean of the stratified CV | Ranking key | – | 0.505 |
| Stratified K-Fold Std | Standard deviation | Spread of the 5 fold accuracies | Shows stability | Large std = unstable | 0.064 |
| SKF Train Acc | Stratified K-Fold training accuracy | Mean accuracy on the training folds of the stratified CV | Needed for the CV gap | Detects overfitting in CV | 1 |
| Train-Test Gap | – | Training Accuracy − Test Accuracy | Overfitting indicator on the split | Rule input | 0.425 |
| SKF Train-Val Gap | – | SKF Train Acc − Stratified K-Fold Mean | Overfitting indicator in CV | Rule input | 0.495 |
| Overfitting Risk | – | HIGH / MODERATE / LOW from the larger gap (>0.20 / >0.10 / ≤0.10) | Labels the risk | Quick filter | HIGH |
| Fit Status | – | OVERFITTING / UNDERFITTING / GOOD FIT (moderate gap) / GOOD FIT (rules in 2.9) | Final diagnosis | Required by the project goal | OVERFITTING |
| Fit/Search Time (sec) | – | Seconds to train (Default) or to run the search | Cost of the model | Practicality | 0.43 |

**Interpreting real values:**
- *Default Logistic Regression:* training 1.0, test 0.575, SKF gap 0.495 → memorised the training pages →
  OVERFITTING.
- *Grid-searched Logistic Regression (C = 0.0001):* training 0.4688, test 0.40 → the gap is small, but training
  accuracy is below 0.50 → UNDERFITTING.
- *K-Fold vs Stratified K-Fold:* some K-Fold Mean values are far below their stratified counterparts (Grid LR
  0.035; Stacking 0.0000 +/- 0.0000). Plain K-Fold does not guarantee each writer appears in every training fold
  in the usual proportion; the file does not record a further reason. The ranking uses the stratified value.

### Sheet "Overfitting Check" (17 rows)

The same rows as Best per Classifier, but only these 11 columns: **Rank, Classifier Name, Tuning, Training
Accuracy \*, Test Accuracy, Train-Test Gap, SKF Train Acc, Stratified K-Fold Mean, SKF Train-Val Gap,
Overfitting Risk, Fit Status**. Each has exactly the meaning given above. **Why:** a compact view focused on
over-/underfitting.

### Sheets "Tuning - Test Accuracy", "Tuning - F1-Score", "Tuning - Stratified K-Fold", "Tuning - Training Accuracy", "Tuning - Train-Test Gap", "Tuning - Fit Status" (17 rows each)

Each sheet shows one metric (named in the sheet title) for every classifier under each tuning strategy. The
values are copied from All Results (a "pivot" view).

| Column Name | Full Form | Meaning | What It Does | Why It Is Needed | Example (Tuning - Test Accuracy) |
|---|---|---|---|---|---|
| Classifier Name | – | Algorithm | Row label | – | LDA |
| Default | – | Metric value with default settings | Baseline | See effect of tuning | 0.65 |
| Grid Search | – | Metric with Grid Search | – | – | 0.675 |
| Random Search | – | Metric with Random Search | – | – | 0.525 |
| Bayesian Optimization | – | Metric with Optuna TPE | – | – | 0.675 |

In "Tuning - Fit Status" the cells contain labels (e.g. OVERFITTING) instead of numbers. In "Tuning - Stratified
K-Fold" the values are Stratified K-Fold Mean. In "Tuning - F1-Score" they are F1-Score (Macro).

### Sheet "Search Logs" (1,094 rows: every candidate setting tried)

| Column Name | Full Form | Meaning | What It Does | Why It Is Needed | Example |
|---|---|---|---|---|---|
| Classifier | – | Which algorithm was being tuned | Groups the rows | – | Logistic Regression |
| Search | Search strategy | Grid Search / Random Search / Bayesian Optimization | Which search produced the row | – | Grid Search |
| Params | Parameters | The candidate hyperparameter setting | Records what was tried | Transparency | C=0.0001, pca__n_components=0.8 |
| Mean Train Acc | Mean inner-CV training accuracy | Average training-fold accuracy for this candidate | Fit during tuning | Gap calculation | 0.4396 |
| Mean CV Acc | Mean inner-CV validation accuracy | Average validation-fold accuracy | Generalisation estimate | Main tuning score | 0.2625 |
| Std CV Acc | Standard deviation of CV accuracy | Spread over the 4 inner folds | Stability | – | 0.0415 |
| Train-Val Gap | – | Mean Train Acc − Mean CV Acc | Overfitting during tuning | Selection rule | 0.1771 |
| Within Gap Target | – | True if gap ≤ 0.15 | Flags acceptable candidates | Selection rule | False |
| Selection Score | – | Score from the overfitting-aware rule (Part 2.7) | Value the search maximises | Picks the final setting | −0.7646 |
| Selected | – | True for the candidate that was chosen | Marks the winner | Links to All Results | True |

*Check with the formula:* gap 0.1771 > 0.15 → score = 0.2625 − (0.1771 − 0.15) − 1 = −0.7646 ✓. It was still
selected because **no** Grid candidate for this classifier met the gap target, so the least-bad one won.

### Sheets "CM - <classifier>" (17 sheets, e.g. "CM - Stacking")

The confusion matrix of each classifier's **chosen (best) tuning** on the 40 test pages.

| Column Name | Full Form | Meaning | What It Does | Why It Is Needed | Example |
|---|---|---|---|---|---|
| (first column, no header) | True writer | Row labels "T:A", "T:AA", … (T = True) | Identifies the actual writer of the test samples in that row | Rows of the matrix | T:A |
| P:A … P:Z (40 columns) | Predicted writer | Column for each predicted writer (P = Predicted) | Each cell = number of test samples of the row's writer predicted as the column's writer | Shows exactly which writers get confused | Row T:A, column P:AE = 1 → one page of A predicted as AE |

Diagonal cells (T:X with P:X) count correct predictions. The total of the diagonal equals the "Confusion Matrix
(Correct/Total)" column (e.g. Stacking 14).

### Sheet "Dataset Info" (columns: Property, Value)

| Column Name | Meaning | Example |
|---|---|---|
| Property | Name of a setting recorded by the pipeline | Train Size |
| Value | Its value | 160 |

Rows (each a property): **Feature File** (alexnet_features_no_relu.npy, the features used); **Label File**
(the labels); **Total Samples** (200); **Original Dims** (4096 features); **PCA Variance** (how PCA size was
set: 80%/95% in grid, 60–95% in random/Bayesian); **Num Classes** (40); **Samples/Class** (5); **Train Size**
(160); **Test Size** (40); **Split Ratio** (80:20); **Stratified Split** (Yes); **K-Fold CV** and **Stratified
K-Fold CV** (5-fold, shuffled); **Tuning Inner CV** (Stratified 4-fold on training set); **Random Search
Iterations** (20); **Bayesian Optimization** (Optuna TPE, 20 trials); **Tuning Objective** (best validation
accuracy among settings with inner gap ≤ 0.15); **HIGH Overfitting** (gap > 0.2); **MODERATE Overfitting**
(gap > 0.1); **Underfitting** (training accuracy < 0.5); **Scaler** (StandardScaler); **Leakage Control**
(Scaler + PCA inside the pipeline); **Ranking** (the ranking rule); **Random State** (42).

### Sheet "Class Labels" (columns: Encoded, Original)

| Column Name | Full Form | Meaning | Example |
|---|---|---|---|
| Encoded | Encoded label | The number used internally for a writer (0–39) | 0 |
| Original | Original label | The writer's name in the dataset | A |

---

## 5.2 Layout B – the five patch classifier workbooks (`2_patched/results/`)

All five files below have **exactly the same 32 sheets and the same columns**. They differ only in which CNN
produced the patch features. The column tables after the five file descriptions apply to **each** of them.

**Common sheets (32):** Best per Classifier, Overfitting Check, All Results, 8 × "Tuning - …", Search Logs,
17 × "CM - <classifier>", Train-Test Split, Dataset Info, Class Labels.
**Common connections:** input = `2_patched/features/<cnn>_patch_features` + shared labels/page groups
(Step 3); produced by `2_patched/code/ml_classifiers_patch_pipeline.py` with `CNN=<cnn>` (Steps 4–8); the same
features feed `3_meta_model/patched…` runs. All Results has 68 rows; Search Logs has 630 rows (Grid 162,
Random 234, Bayesian 234).

### 5.2.1 `ml_classifiers_patch_results_alexnet.xlsx`
- **Represents:** 17 classifiers × 4 tunings on **AlexNet FC7 (no ReLU, 4,096-D)** patch features.
- **Its own numbers:** rank 1 *Logistic Regression* (Grid): train page accuracy 1.0, **test page accuracy 0.95
  (38/40)**, train patch 0.7724, test patch 0.6278; Fit Status page *GOOD FIT*, patch *GOOD FIT (moderate
  gap)*. Rank 2 *LDA* (Grid): test page 0.95. Rank 3 *Stacking* (Bayesian): test page 0.90 (36/40).
- **Connection:** its features also feed `3_meta_model/patched`.

### 5.2.2 `ml_classifiers_patch_results_vgg16.xlsx`
- **Represents:** the same experiment on **VGG16 FC7 (no ReLU, 4,096-D)** patch features.
- **Its own numbers:** rank 1 *LDA* (Random): test page 0.875 (35/40), test patch 0.5188; rank 2 *Neural
  Network (MLP)* (Random): test page 0.70; rank 3 *Perceptron* (Bayesian): test page 0.60, patch Fit Status
  *UNDERFITTING*.
- **Connection:** its features also feed `3_meta_model/patched_vgg16`.

### 5.2.3 `ml_classifiers_patch_results_resnet50.xlsx`
- **Represents:** the experiment on **ResNet50 global-average-pooled (2,048-D)** patch features.
- **Its own numbers:** rank 1 *Stacking* (Bayesian): test page 0.875 (35/40); rank 2 *LDA* (Default): test
  page 0.90 (36/40); rank 3 *Logistic Regression* (Random): test page 0.825. (Ranking uses the 5-fold CV page
  accuracy before test accuracy, so rank 1 need not have the highest test value.)
- **Connection:** its features also feed `3_meta_model/patched_resnet50`.

### 5.2.4 `ml_classifiers_patch_results_mobilenet.xlsx`
- **Represents:** the experiment on **MobileNetV2 global-average-pooled (1,280-D)** patch features.
- **Its own numbers:** ranks 1–3 *Stacking* (Random), *LDA* (Bayesian), *Logistic Regression* (Grid), each with
  test page accuracy 0.925 (37/40).
- **Connection:** its features also feed `3_meta_model/patched_mobilenet`.

### 5.2.5 `ml_classifiers_patch_results_efficientnet.xlsx`
- **Represents:** the experiment on **EfficientNet-B0 global-average-pooled (1,280-D)** patch features.
- **Its own numbers:** rank 1 *LDA* (Default): test page 0.875, test patch 0.6930; rank 2 *Stacking* (Random):
  test page 0.925 (37/40); rank 3 *Voting* (Random): test page 0.85.
- **Connection:** its features also feed `3_meta_model/patched_efficientnet`.

### Sheets "All Results" (68 rows) and "Best per Classifier" (17 rows) – columns for all five files

"Best per Classifier" = the same 33 columns **plus `Rank` first** (34 columns). Example values are from
Logistic Regression in the AlexNet file.

| Column Name | Full Form | Meaning | What It Does | Why It Is Needed | Example |
|---|---|---|---|---|---|
| Rank *(Best only)* | – | Order after sorting: rows without problems (HIGH overfitting / underfitting) first, then SGKF Page Acc Mean, then Test Page Accuracy | Summary order | Readability | 1 |
| Classifier Name | – | Algorithm | Row identity | – | Logistic Regression |
| Category | Algorithm family | Linear, Ensemble… | Grouping | – | Linear |
| Tuning | Tuning strategy | Default/Grid/Random/Bayesian | How settings were chosen | – | Grid Search |
| Best Hyperparameters | – | Chosen settings | Exact model | Reproducibility | C=0.001, pca__n_components=64 |
| Inner CV Train Acc (patch) | Inner cross-validation training accuracy, patch level | Mean training-fold patch accuracy of the chosen setting (Stratified Group 4-fold on training pages) | Fit during tuning | Selection rule | 0.7929 |
| Inner CV Val Acc (patch) | Inner CV validation accuracy, patch level | Mean validation-fold patch accuracy | Tuning score | Generalisation estimate | 0.5572 |
| Train Page Accuracy | – | Share of the 160 training pages whose patch-vote is correct | Page-level fit | Gap and underfitting check | 1.0000 |
| Test Page Accuracy | – | Share of the 40 test pages identified correctly by patch voting | **Headline result** for the real task | Final performance | 0.95 |
| Test Pages Correct | – | Correct test pages / 40 | Count form | Easy to read | 38/40 |
| Page Train-Test Gap | – | Train Page Accuracy − Test Page Accuracy | Page overfitting indicator | Rule input | 0.05 |
| GKF Page Acc Mean | Group K-Fold page accuracy (mean) | 5-fold CV over all 200 pages, grouped by page, page-level validation accuracy | Extra estimate | Robustness | 0.805 |
| SGKF Page Train Acc | Stratified Group K-Fold page training accuracy | Mean page accuracy on the training folds | Needed for the CV gap | – | 0.995 |
| SGKF Page Acc Mean | SGKF page validation accuracy (mean) | Mean page accuracy on held-out folds (grouped by page, balanced by writer) | **Main CV estimate**, ranking key | – | 0.92 |
| SGKF Page Acc Std | – | Standard deviation over the 5 folds | Stability | – | 0.0326 |
| SGKF Page Gap | – | SGKF Page Train Acc − SGKF Page Acc Mean | CV overfitting indicator | Rule input | 0.075 |
| Overfitting Risk (page) | – | HIGH/MODERATE/LOW from the larger page gap | Risk label | – | LOW |
| Fit Status (page) | – | Diagnosis at page level (Part 2.9) | Final page-level label | – | GOOD FIT |
| Training Accuracy * (patch) | Training accuracy, patch level | Share of the 3,176 training patches classified correctly | Patch-level fit | Gap/underfitting | 0.7724 |
| Test Accuracy (patch) | – | Share of the 798 test patches classified correctly, before voting | Single-patch difficulty | Stricter view | 0.6278 |
| Precision (Macro, patch) | Macro precision on test patches | Average over writers of TP/(TP+FP) | – | – | 0.6232 |
| Recall (Macro, patch) | Macro recall on test patches | Average over writers of TP/(TP+FN) | – | – | 0.6276 |
| F1-Score (Macro, patch) | Macro F1 on test patches | Balance of precision and recall | – | – | 0.6168 |
| ROC-AUC (Macro OvR, patch) | Macro one-vs-rest AUC on test patches | Ranking quality of patch probabilities | – | – | 0.9709 |
| Confusion Matrix (patch Correct/Total) | – | Correct test patches / 798 | Count form of Test Accuracy (patch) | – | 501/798 |
| Group K-Fold CV (5, patch) | – | "mean +/- std" patch validation accuracy over 5 page-grouped folds | Patch-level CV | – | 0.5053 +/- 0.0439 |
| Stratified Group K-Fold CV (5, patch) * | – | "mean +/- std" patch validation accuracy over 5 SGKF folds | Main patch-level CV (\*) | – | 0.5959 +/- 0.0246 |
| SGKF Patch Train Acc | – | Mean patch accuracy on SGKF training folds | CV gap input | – | 0.7844 |
| SGKF Patch Acc Mean | – | Mean of the previous text column | Numeric version | – | 0.5959 |
| Patch Train-Test Gap | – | Training Accuracy (patch) − Test Accuracy (patch) | Patch overfitting indicator | – | 0.1445 |
| SGKF Patch Gap | – | SGKF Patch Train Acc − SGKF Patch Acc Mean | CV patch overfitting indicator | – | 0.1884 |
| Overfitting Risk (patch) | – | Risk from the larger patch gap | – | – | MODERATE |
| Fit Status (patch) | – | Diagnosis at patch level | – | – | GOOD FIT (moderate gap) |
| Fit/Search Time (sec) | – | Seconds for training or the whole search | Cost | – | 31.4 |

**Interpreting:** page accuracy is usually higher than patch accuracy because voting over ~20 patches corrects
individual mistakes (Part 2.11). Example above: 63% of single patches are right, but 95% of pages.

### Sheet "Overfitting Check" (17 rows, 17 columns)
Columns: **Rank, Classifier Name, Tuning, Train Page Accuracy, Test Page Accuracy, Page Train-Test Gap, SGKF
Page Train Acc, SGKF Page Acc Mean, SGKF Page Gap, Overfitting Risk (page), Fit Status (page), Training
Accuracy \* (patch), Test Accuracy (patch), Patch Train-Test Gap, SGKF Patch Gap, Overfitting Risk (patch),
Fit Status (patch)**: same meanings as in the table above; a compact fit-diagnosis view.

### Sheets "Tuning - Test Page Acc", "Tuning - SGKF Page Acc", "Tuning - Test Patch Acc", "Tuning - F1 patch", "Tuning - Page Gap", "Tuning - Patch Gap", "Tuning - Fit Status page", "Tuning - Fit Status patch"
Columns **Classifier Name, Default, Grid Search, Random Search, Bayesian Optimization** (meaning exactly as in
Layout A). The metric shown is named in the sheet title: Test Page Accuracy, SGKF Page Acc Mean, Test Accuracy
(patch), F1-Score (Macro, patch), Page Train-Test Gap, Patch Train-Test Gap, Fit Status (page), Fit Status
(patch).

### Sheet "Search Logs" (630 rows)
Columns: **Classifier, Search, Params, Mean Train Acc (patch), Mean CV Acc (patch), Std CV Acc, Train-Val Gap,
Within Gap Target, Selection Score, Selected**. Same meanings as Layout A, except the accuracies are
**patch-level** and the inner CV is **Stratified Group 4-fold on the training pages** (grouped by page).

### Sheets "CM - <classifier>" (17 sheets)
Same structure as Layout A (first column T:<writer>, columns P:A … P:Z), but cells count **test patches**
(total 798), not pages.

### Sheet "Train-Test Split" (200 rows)

| Column Name | Full Form | Meaning | What It Does | Why It Is Needed | Example |
|---|---|---|---|---|---|
| Writer | – | Writer label | Groups pages | – | A |
| Page | – | Page identifier "writer/page" | Identifies the page | – | A/page_1 |
| Set | – | Train or Test | Shows where the page was used | Proves the page-level split | Test |
| Patches | – | Number of patches cut from that page | Sample count per page | Explains 3,176/798 totals | 18 |

### Sheet "Dataset Info" (Property, Value)
Rows: **Feature File** (which CNN features, e.g. "vgg16_patch_features.csv (VGG16 FC7, no ReLU)"); **Samples**
(3974); **Sample** (224 × 224 handwriting patch); **Original Dims** (feature length, e.g. 4096 or 2048 or 1280);
**Writers (classes)** (40); **Pages** (200); **Patches per page** (14–20); **Train** (160 pages / 3176
patches); **Test** (40 pages / 798 patches); **Split** (80:20 by page, one test page per writer, seed 42);
**Group K-Fold CV**; **Stratified Group K-Fold CV**; **Tuning Inner CV** (Stratified Group 4-fold on training
pages); **Search iterations** (20; fewer for slow models); **Bayesian Optimization**; **Tuning Objective**;
**Page prediction** (mean class probability over the page's patches); **HIGH/MODERATE Overfitting**;
**Underfitting**; **Fit Status (page)** (writer per page, the real task); **Fit Status (patch)** (single patch,
stricter); **PCA** (32/64/96/128 components, randomized, fitted per fold); **Leakage Control** (split and every
CV grouped by page; scaler + PCA inside the pipeline); **Ranking**; **Random State** (42).

### Sheet "Class Labels"
Same as Layout A (Encoded 0–39 → Original A … AN).

---

## 5.3 Layout C – `2_patched/results/alexnet_finetune_results.xlsx`

**What it represents:** AlexNet **fine-tuned** on the patches: the network up to FC7 is frozen, its last layer is
replaced by a new 4,096 → 40 layer and only that layer is trained (163,880 trainable numbers, 0.29% of the
network), in four variants.
**Why it is used:** to test transfer learning with L1/L2 regularisation and data augmentation, instead of a
separate classifier.
**Sheets (16):** Summary, All Metrics, Validation Search, Epoch Curves, 8 confusion matrices ("CM page - …" and
"CM patch - …" for each variant; sheet names are cut at 31 characters, so "No regularization, no" = "No
regularization, no augmentation"), Train-Test Split, Model Info, Dataset Info, Class Labels.
**Connections:** uses the patches and the same page split as Layout B; produced by
`2_patched/code/alexnet_finetune_patches.py` (+ `alexnet_finetune_lib.py`); the trained layers are saved in
`2_patched/models/`; the fine-tuning recipe is reused by `3_meta_model/patched_alexnet_finetune`.

**Its own numbers:** rank 1 *L1 + augmentation* (λ = 0.003, 13 epochs): test page accuracy 0.80 (32/40), test
patch 0.5551, both fit statuses *GOOD FIT (moderate gap)*. Rank 4 *No regularization, no augmentation*
(1 epoch): test page 0.65 (26/40), page *OVERFITTING*.

### Sheet "All Metrics" (4 rows, one per variant)

Columns shared with Layout B (Train Page Accuracy … Fit Status (patch)) have **exactly the Layout B meaning**
(page = patch vote; GKF/SGKF = 5-fold CV over all 200 pages grouped by page, retraining the output layer in
every fold). The columns specific to this file:

| Column Name | Full Form | Meaning | What It Does | Why It Is Needed | Example |
|---|---|---|---|---|---|
| Rank | – | Order: fewest problems first, then SGKF Page Acc Mean, then Test Page Accuracy | Summary order | – | 1 |
| Variant | – | Regularisation/augmentation setting | Identifies the model | – | L1 + augmentation |
| Penalty | – | L1, L2 or none | Weight penalty type | Regularisation | L1 |
| Lambda | λ, penalty strength | Chosen on validation pages | Controls how hard weights are pushed to 0 | Prevents memorising | 0.003 |
| Augmentation | Data augmentation | Yes/No | Whether altered copies were used | More variety | Yes |
| Epochs | – | Number of training passes chosen on validation pages | Training length | Too many → overfit | 13 |
| Validation Acc (patch, selection) | – | Patch accuracy on the validation pages (one per writer, taken from training pages) at the chosen λ/epoch | Shows the selection result | Test pages never used for choices | 0.5044 |
| Train Page Accuracy … SGKF Page Gap | – | As Layout B | – | – | 0.9188, 0.80, 32/40, 0.1187, 0.665, 0.9113, 0.75, 0.0612, 0.1613 |
| Overfitting Risk (page), Fit Status (page) | – | As Layout B | – | – | MODERATE, GOOD FIT (moderate gap) |
| Training Accuracy * (patch) … Fit Status (patch) | – | As Layout B | – | – | 0.6584, 0.5551, 0.6135, 0.5553, 0.5461, 0.9634, 443/798, 0.4379 +/- 0.0593, 0.5139 +/- 0.0433, 0.6662, 0.5139, 0.1032, 0.1523, MODERATE, GOOD FIT (moderate gap) |
| Time (sec) | – | Seconds for selection + training + CV of the variant | Cost | – | 19.1 |

### Sheet "Summary" (4 rows, 20 columns)
A shorter view of All Metrics with: **Rank, Variant, Penalty, Lambda, Augmentation, Epochs, Train Page
Accuracy, Test Page Accuracy, Test Pages Correct, Page Train-Test Gap, SGKF Page Acc Mean, SGKF Page Gap, Fit
Status (page), Training Accuracy \* (patch), Test Accuracy (patch), Patch Train-Test Gap, SGKF Patch Gap, Fit
Status (patch), F1-Score (Macro, patch), ROC-AUC (Macro OvR, patch)**: same meanings and values.

### Sheet "Validation Search" (11 rows: every λ tried for every variant)

| Column Name | Full Form | Meaning | What It Does | Why It Is Needed | Example |
|---|---|---|---|---|---|
| variant | – | Variant name | Groups rows | – | No regularization, no augmentation |
| penalty | – | L1 / L2 / none | – | – | none |
| lambda | λ | Penalty strength tried (L2: 0.01, 0.03, 0.1, 0.3, 1; L1: 0.001, 0.003, 0.01, 0.03; 0 otherwise) | Candidate setting | – | 0 |
| augmentation | – | True/False | – | – | False |
| best_epoch | – | Epoch (1–60) with the best selection score for this λ | Chosen training length | – | 1 |
| train_acc | – | Patch accuracy on the fitting pages (training pages minus validation pages) at best_epoch | Fit | Gap | 0.5305 |
| val_acc | – | Patch accuracy on the validation pages | Generalisation | Selection | 0.3902 |
| train_page_acc | – | Page accuracy on fitting pages | Page fit | Gap | 0.7583 |
| val_page_acc | – | Page accuracy on validation pages | Main selection criterion | – | 0.525 |
| patch_gap | – | train_acc − val_acc | Overfitting | Rule | 0.1403 |
| page_gap | – | train_page_acc − val_page_acc | Overfitting | Rule | 0.2333 |
| score | Selection score | If both gaps ≤ 0.18: val_page_acc + 0.5 × val_acc; otherwise −1 − (larger gap − 0.18) | Ranks candidates | Overfitting-aware choice | −1.0533 |
| selected | – | True for the λ chosen for that variant | Marks the winner | – | True |

*Check:* larger gap 0.2333 − 0.18 = 0.0533 → score = −1.0533 ✓ (only one λ exists for this variant, so it is
selected anyway).

### Sheet "Epoch Curves" (660 rows = 11 λ-runs × 60 epochs)

| Column Name | Meaning | Example |
|---|---|---|
| variant | Variant name | No regularization, no augmentation |
| lambda | λ of this run | 0 |
| epoch | Epoch number 1–60 | 1 |
| loss | Cross-entropy (+ penalty) of the last training batch of that epoch | 2.1095 |
| train_acc | Patch accuracy on fitting pages after this epoch | 0.5305 |
| val_acc | Patch accuracy on validation pages | 0.3902 |
| train_page_acc | Page accuracy on fitting pages | 0.7583 |
| val_page_acc | Page accuracy on validation pages | 0.525 |

**Why:** these are the learning curves used to pick the epoch; rising train accuracy with flat validation
accuracy shows the onset of overfitting.

### Sheets "CM page - <variant>" and "CM patch - <variant>" (8 sheets)
Same structure as the other confusion matrices (T:<writer> rows, P:<writer> columns). **page** = 40 test pages
after voting; **patch** = 798 test patches.

### Sheet "Train-Test Split"
Columns **Writer, Page, Set, Patches**, as in Layout B (the same split).

### Sheet "Model Info" (Property, Value)
Rows: **Pre-trained weights** (torchvision AlexNet, ImageNet); **Frozen layers** (conv1–5, FC6, FC7);
**Frozen parameters** (57,003,840 numbers not trained); **Removed layer** (FC8 4096 → 1000 ImageNet classes);
**New output layer** (FC8 4096 → 40 writers); **Trainable parameters** (163,880 = 4096 × 40 + 40);
**Loss** (cross-entropy + L1/L2 penalty on FC8 weights); **Optimizer** (Adam, lr 0.001, batch 128, up to 60
epochs); **Augmentation** (the exact transforms); **Augmented copies** (10 per image + clean image, one drawn
per epoch); **Selection** (λ and epochs chosen on validation pages with gap ≤ 0.18 at both levels).

### Sheet "Dataset Info" (Property, Value)
Rows: **Images**, **Pages** (200), **Writers** (40), **Split**, **Train** (160 pages / 3176 patches), **Test**
(40 / 798), **Page prediction**, **Validation (selection)** (one page per writer held out from training pages),
**Group K-Fold CV**, **Stratified Group K-Fold CV**, **HIGH Overfitting**, **Underfitting**, **Random State**.

### Sheet "Class Labels"
As before.

---

## 5.4 Layout D – the six meta-model workbooks (`3_meta_model/<run>/results/ml_meta_model_<run>_results.xlsx`)

All six share **the same 22 sheets**: Summary, All Metrics, Data Split, Split Sizes, 16 confusion-matrix
sheets ("CM FAC - <classifier>" and "CM FIX - <classifier>" for the **top 8** classifiers), Dataset Info, Class
Labels. They are produced by `3_meta_model/code/ml_meta_model_pipeline.py` (`--data normal|patched`,
`--cnn …`). **FAC = FACULTY variant = the "META" columns; FIX = FIXED META.** The meta model's input tables are
also saved in each run's `features/` folder (`meta_features_<run>.npz/.csv`).

Differences inside this layout (not comparisons of results):
- `normal`: features from `1_normal`; **one image per page** (so Rows = Pages); **5 repeats**; All Metrics has
  45 columns.
- The five patched runs: patch features (page meta features = probabilities averaged over the page's patches);
  **3 repeats**; All Metrics has **47 columns** (two extra per-patch columns).

### 5.4.1 `3_meta_model/normal/results/ml_meta_model_normal_results.xlsx`
- **Represents:** the faculty's base + meta scheme on the 200 normal AlexNet whole-page features. Testing 1 is
  the same stratified 40-page test set as `1_normal`.
- **Its own numbers (rank 1, Voting):** OLD test 0.625; BASE test 0.4375; META train 0.9643, META inner-CV train
  0.9742, META inner-CV validation 0.8512, META test 0.4375 (14/32); FIXED META test 0.375; repeated-draw means:
  META 0.5188, FIXED META 0.4250, BASE 0.5062.

### 5.4.2 `3_meta_model/patched/results/ml_meta_model_patched_results.xlsx`
- **Represents:** the scheme on **AlexNet** patch features (rows = 3,974 patches; meta samples = pages).
- **Its own numbers (rank 1, LDA):** OLD test 0.925; BASE test 0.875; META train 1.0, META test 0.9062; FIXED
  META test 0.9375; means: META 0.8854, FIXED META 0.9167, BASE 0.8750.

### 5.4.3 `3_meta_model/patched_vgg16/results/ml_meta_model_patched_vgg16_results.xlsx`
- **Represents:** the scheme on **VGG16** patch features.
- **Its own numbers (rank 1, Voting):** OLD test 0.90; BASE test 0.8438; META test 0.8438; FIXED META test
  0.8438; means: META 0.8542, FIXED META 0.8646, BASE 0.8229.

### 5.4.4 `3_meta_model/patched_resnet50/results/ml_meta_model_patched_resnet50_results.xlsx`
- **Represents:** the scheme on **ResNet50** patch features.
- **Its own numbers (rank 1, Logistic Regression):** OLD test 0.95; BASE test 1.0; META test 0.9375; FIXED META
  test 0.9062; means: META 0.9062, FIXED META 0.9062, BASE 0.9375.

### 5.4.5 `3_meta_model/patched_mobilenet/results/ml_meta_model_patched_mobilenet_results.xlsx`
- **Represents:** the scheme on **MobileNetV2** patch features.
- **Its own numbers (rank 1, Voting):** OLD test 0.925; BASE test 0.9375; META test 0.8438; FIXED META test
  0.9375; means: META 0.8854, FIXED META 0.9479, BASE 0.9479.

### 5.4.6 `3_meta_model/patched_efficientnet/results/ml_meta_model_patched_efficientnet_results.xlsx`
- **Represents:** the scheme on **EfficientNet-B0** patch features.
- **Its own numbers (rank 1, Voting):** OLD test 0.925; BASE test 1.0; META test 0.9375; FIXED META test 0.9375;
  means: META 0.9375, FIXED META 0.9479, BASE 0.9167.

### Sheet "All Metrics" (17 rows: one per base classifier) – columns for all six files

Example values: Voting in the `normal` file.

| Column Name | Full Form | Meaning | What It Does | Why It Is Needed | Example |
|---|---|---|---|---|---|
| Rank | – | Order by FIXED META Test2 Mean, then FIXED META Test Acc (highest first) | Summary order | – | 1 |
| Classifier Name | – | Base classifier (default settings) | Row identity | – | Voting |
| Category | – | Algorithm family | – | – | Ensemble (Voting: LR+LDA+SVM+ET) |
| OLD Train Acc (Training 1, 160) | – | Page accuracy of a single model on its own 160 training pages | Reference fit | – | 1.0 |
| OLD Test Acc (Testing 1, 40) | – | Page accuracy of that model on the 40 Testing 1 pages | Reference result | – | 0.625 |
| OLD Gap | – | OLD Train − OLD Test | Overfitting of the reference model | – | 0.375 |
| OLD Overfitting Risk | – | HIGH/MODERATE/LOW from OLD Gap | – | – | HIGH |
| OLD Test Acc per patch (Testing 1) *(patched files only)* | – | Patch accuracy (before voting) of the OLD model on Testing 1 | Single-patch view | – | 0.6416 (patched, LDA) |
| BASE Train Acc (Training 2, 128) | – | Page accuracy of the base model on its own 128 training pages | Base fit | – | 1.0 |
| BASE Test Acc (Testing 2, 32) | – | Page accuracy of the base model on the 32 Testing 2 pages | Base result on the meta test pages | Reference for the meta model | 0.4375 |
| BASE ROC-AUC (Testing 2) | – | Macro one-vs-rest AUC of base probabilities on Testing 2 (over writers present) | Ranking quality | – | 0.9163 |
| BASE Test Acc per patch (Testing 2) *(patched files only)* | – | Patch accuracy of the base model on Testing 2 | – | – | 0.5928 (patched, LDA) |
| META Train Acc (168) | – | Meta model accuracy on its own 168 training samples | Meta fit | Gap | 0.9643 |
| META Inner CV Train Acc | – | Mean training-fold accuracy of the meta model, Stratified 4-fold on the 168 meta samples | CV fit | CV gap | 0.9742 |
| META Inner CV Val Acc | – | Mean validation-fold accuracy of that CV | CV generalisation | – | 0.8512 |
| META Test Acc (Testing 2, 32) | – | Meta model accuracy on the 32 Testing 2 pages | **Final META result** | – | 0.4375 |
| META Precision (Macro) | – | Macro precision on Testing 2 | – | – | 0.3102 |
| META Recall (Macro) | – | Macro recall on Testing 2 | – | – | 0.3889 |
| META F1-Score (Macro) | – | Macro F1 on Testing 2 | – | – | 0.3333 |
| META ROC-AUC (Macro OvR) | – | Macro AUC of meta probabilities on Testing 2 | – | – | 0.8448 |
| META Confusion Matrix (Correct/Total) | – | Correct Testing 2 pages / 32 | Count form | – | 14/32 |
| META Train-Test Gap | – | META Train Acc − META Test Acc | Overfitting | Rule | 0.5268 |
| META Inner CV Gap | – | META Inner CV Train − META Inner CV Val | CV overfitting | Rule | 0.123 |
| META Overfitting Risk | – | From the larger META gap | – | – | HIGH |
| META Fit Status | – | Diagnosis (gap > 0.2 → OVERFITTING; train < 0.5 → UNDERFITTING; …) | – | – | OVERFITTING |
| META Test2 Acc (5 splits) | – | "mean +/- std" of META test accuracy over 5 different Training 2/Testing 2 draws (3 in patched files: "(3 splits)") | Stability over splits | One draw of 32 pages is noisy | 0.5188 +/- 0.1425 |
| META Test2 Mean | – | Mean of the previous column | Numeric version | – | 0.5188 |
| FIXED META Train Acc (168) … FIXED META Test2 Mean | – | **The same 15 measurements for the FIXED META variant** (out-of-fold Training 2 inputs) | – | – | 0.9405, 0.9484, 0.3571, 0.375, 0.2895, 0.3158, 0.2982, 0.8558, 12/32, 0.5655, 0.5913, HIGH, OVERFITTING, 0.4250 +/- 0.0648, 0.425 |
| BASE Test2 Acc (5 splits) | – | "mean +/- std" of the base model's Testing 2 accuracy over the draws | Base stability | – | 0.5062 +/- 0.1135 |
| BASE Test2 Mean | – | Numeric mean | – | – | 0.5062 |
| FIXED minus (Test2 Mean) | FIXED META minus META | FIXED META Test2 Mean − META Test2 Mean | Effect of out-of-fold inputs | – | 0.4250 − 0.5188 = −0.0938 |
| FIXED minus BASE (Test2 Mean) | – | FIXED META Test2 Mean − BASE Test2 Mean | Effect of the meta stage over the base model alone | – | 0.4250 − 0.5062 = −0.0812 |
| Time (sec) | – | Seconds for this base classifier's whole run | Cost | – | 14.1 |

**Interpreting the META vs FIXED META columns (within one file):** in the META variant the meta model learns
from Training 2 predictions made on the base model's *own training pages*. Those predictions are almost always
correct and very confident, so the meta model sees "easy" training data. This explains values like *META Inner
CV Val Acc 0.8512* next to *META Test Acc 0.4375* in the `normal` file: the inner CV is run on the 168 meta
samples, most of which carry these over-confident in-sample predictions. FIXED META uses out-of-fold Training 2
predictions instead, which look like the predictions the base model makes on new pages.

### Sheet "Summary" (17 rows, 22 columns)
A shorter view of All Metrics with: **Rank, Classifier Name, OLD Train Acc (Training 1, 160), OLD Test Acc
(Testing 1, 40), OLD Gap, BASE Test Acc (Testing 2, 32), META Train Acc (168), META Inner CV Train Acc, META
Inner CV Val Acc, META Test Acc (Testing 2, 32), META Train-Test Gap, META Fit Status, FIXED META Train Acc
(168), FIXED META Inner CV Train Acc, FIXED META Inner CV Val Acc, FIXED META Test Acc (Testing 2, 32), FIXED
META Train-Test Gap, FIXED META Fit Status, BASE Test2 Acc (N splits), META Test2 Acc (N splits), FIXED META
Test2 Acc (N splits), FIXED minus (Test2 Mean)**: same meanings and values as in All Metrics.

### Sheet "Data Split" (200 rows)

| Column Name | Full Form | Meaning | What It Does | Why It Is Needed | Example |
|---|---|---|---|---|---|
| Page | – | Page identifier. `normal`: writer/running number (A/0 … AN/199); patched: writer/page name | Identifies the page | – | A/page_1 |
| Writer | – | Writer label | – | – | A |
| Set | – | "Training 2 (base train, meta train)", "Testing 1 (meta train)" or "Testing 2 (meta test)" | Where the page was used (main draw, seed 42) | Shows the faculty split | Testing 1 (meta train) |
| Rows (images/patches) | – | Number of feature rows for the page: 1 (normal) or its patch count (patched) | Sample count | Explains totals | 18 |

### Sheet "Split Sizes"

| Column Name | Meaning | Example (patched) |
|---|---|---|
| Set | The split name | Training 2 (base train, meta train) |
| Pages | Number of pages in that set | 128 |
| Rows | Number of feature rows (images or patches) | 2540 |

Totals: Training 2 = 128 pages, Testing 1 = 40, Testing 2 = 32. Patched rows: 2,540 / 798 / 636.

### Sheets "CM FAC - <classifier>" and "CM FIX - <classifier>" (16 sheets, top 8 classifiers)
Confusion matrices of the **META (FACULTY)** and **FIXED META** variants on the 32 Testing 2 pages (rows
T:<writer>, columns P:<writer>). Only 32 of the 40 writers have a Testing 2 page, so 8 rows are all zero.

### Sheet "Dataset Info" (Property, Value)
Rows: **Features (CNN, layer)** (path of the feature file); **Rows** (200 or 3974); **Pages** (200); **Writers**
(40); **Split 1** (200 → Training 1 160 + Testing 1 40); **Split 2** (Training 1 → Training 2 128 + Testing 2
32, one page from each of 32 random writers); **Base model trains on**; **Meta model trains on** (168);
**Meta model tested on** (32); **Meta model** (StandardScaler + Logistic Regression); **Meta features** (40
class probabilities, page-averaged for patches); **FACULTY variant**; **FIXED variant** (3-fold out-of-fold
inside Training 2, grouped by page); **Base settings** (defaults inside StandardScaler + PCA: 95% for normal,
128 randomized components for patched); **Meta inner CV** (Stratified 4-fold on 168); **Repeats** (5 or 3);
**HIGH Overfitting**; **Underfitting**; **Random State** (42).

### Sheet "Class Labels"
As before.

---

## 5.5 Layout E – `3_meta_model/patched_alexnet_finetune/results/ml_meta_model_patched_alexnet_finetune_results.xlsx`

**What it represents:** the faculty's scheme with the **fine-tuned AlexNet** (Layout C recipe) as the base
model, on the patches, for two base variants: *Fine-tuned AlexNet (L2 + augmentation)* and *Fine-tuned AlexNet
(L1 + augmentation)*.
**Why:** tests the meta stage on top of the fine-tuned network.
**Sheets (11):** Summary, All Metrics, Data Split, Split Sizes, CM - L2 META, CM - L2 FIXED META, CM - L1 META,
CM - L1 FIXED META, Model Info, Dataset Info, Class Labels.
**Connections:** produced by `3_meta_model/code/ml_meta_model_alexnet_finetune.py`; same splits as
`3_meta_model/patched`; 3 repeats. For each base variant, λ and epochs are chosen on validation pages taken
from that model's own training pages (Training 2 for BASE, Training 1 for OLD).

**Its own numbers:** *L2 + augmentation* (λ 0.1 on Training 2, 2 epochs): OLD test 0.80; BASE test 0.4688;
META test 0.8125; FIXED META test 0.8438; means: META 0.7917, FIXED META 0.8333, BASE 0.5000.
*L1 + augmentation* (λ 0.01, 14 epochs): OLD test 0.80; BASE test 0.50; META and FIXED META test 0.8125 /
0.8438; means: META 0.7917, FIXED META 0.7917, BASE 0.5833.

### Sheet "All Metrics" (2 rows, 49 columns)
All Layout D columns (patched version), with these differences:

| Column Name | Full Form | Meaning | What It Does | Why It Is Needed | Example |
|---|---|---|---|---|---|
| Base Model | – | Replaces "Classifier Name": which fine-tuned AlexNet | Row identity | – | Fine-tuned AlexNet (L2 + augmentation) |
| Penalty | – | L1 or L2 | Regularisation type | – | L2 |
| Lambda (Training 2) | λ | Penalty strength chosen when training the base model on Training 2 | Base setting | – | 0.1 |
| Epochs (Training 2) | – | Epochs chosen for the base model on Training 2 | Base setting | – | 2 |
| *(no Category column)* | | | | | |
| FIXED minus META (Test2 Mean) | – | FIXED META Test2 Mean − META Test2 Mean (same as Layout D's "FIXED minus (Test2 Mean)") | – | – | 0.8333 − 0.7917 = 0.0417 |
| (all other columns) | | Identical meanings to Layout D (OLD, BASE, META, FIXED META, repeats "(3 splits)", FIXED minus BASE, Time) | | | |

### Sheet "Summary" (2 rows, 24 columns)
**Rank, Base Model, Lambda (Training 2), OLD Train Acc (Training 1, 160), OLD Test Acc (Testing 1, 40), BASE
Train Acc (Training 2, 128), BASE Test Acc (Testing 2, 32), META Train Acc (168), META Inner CV Train Acc, META
Inner CV Val Acc, META Test Acc (Testing 2, 32), META Train-Test Gap, META Fit Status, FIXED META Train Acc
(168), FIXED META Inner CV Train Acc, FIXED META Inner CV Val Acc, FIXED META Test Acc (Testing 2, 32), FIXED
META Train-Test Gap, FIXED META Fit Status, BASE Test2 Acc (3 splits), META Test2 Acc (3 splits), FIXED META
Test2 Acc (3 splits), FIXED minus META (Test2 Mean), FIXED minus BASE (Test2 Mean)**: same meanings as All
Metrics.

### Sheet "Data Split" (columns Page, Writer, Set) and "Split Sizes" (columns Set, Pages)
As Layout D, without the row-count columns.

### Sheets "CM - L2 META", "CM - L2 FIXED META", "CM - L1 META", "CM - L1 FIXED META"
Confusion matrices of each meta variant for each base model on the 32 Testing 2 pages.

### Sheet "Model Info"
Identical to Layout C's Model Info (frozen AlexNet, new 4,096 → 40 layer, Adam, augmentation, selection rule).

### Sheet "Dataset Info"
Rows: **Images**, **Pages**, **Writers**, **Split 1**, **Split 2**, **Base model trains on**, **Base model
selection** (λ + epochs on one page per writer held out from Training 2), **Meta model**, **Meta features**,
**META variant**, **FIXED META variant**, **Meta trains on**, **Meta tested on**, **Meta inner CV**,
**Repeats** (3), **HIGH Overfitting**, **Underfitting**, **Random State**.

### Sheet "Class Labels"
As before.

---

## 5.6 Supporting data file (not an Excel workbook)

`2_patched/features/alexnet_patch_index.csv` lists every patch: **Page** (writer/page), **Writer**, **Patch**
(0–19, ordered by ink), **Left**, **Top** (pixel position of the patch's top-left corner in the page), **Ink
Ratio** (share of handwriting pixels after removing ruled lines, e.g. 0.11 = 11%). All CNN feature files use
this row order.

---

# Part 6 – Where every value comes from (data tracing)

| Value / column family | Origin | Calculated, extracted, predicted or provided? | Generated in step | Used next for | Input / intermediate / final |
|---|---|---|---|---|---|
| Writer labels, Class Labels | Folder names in `dataset/done` | Provided | 1 | Every training and metric | Input |
| Page names, Train-Test Split, Data Split, Split Sizes | Seeded random split | Calculated | 4 / 10 | Training and testing | Intermediate |
| Patches, Patches per page, Ink Ratio | Patch extraction rules | Calculated | 2b | Feature extraction | Intermediate |
| Feature File, Original Dims | CNN feature extraction | Extracted | 3 | Classifiers | Intermediate |
| Best Hyperparameters, Params, Inner CV …, Selection Score, Selected | Hyperparameter search | Calculated (CV) | 6 | Final model choice | Intermediate |
| Training/Test Accuracy, Precision, Recall, F1, ROC-AUC, Correct/Total | Comparing predictions with labels | Predicted, then calculated | 7 | Fit diagnosis, ranking | Final |
| CM sheets | Counting prediction/label pairs | Calculated | 7 | Error analysis | Final |
| K-Fold / SKF / GKF / SGKF columns | Repeated retraining on folds | Calculated | 7 | Fit diagnosis, ranking | Final |
| Page accuracies, Test Pages Correct | Averaging patch probabilities per page | Predicted (voting), then calculated | 7 | Fit status (page), ranking | Final |
| Gaps | Differences of accuracies | Calculated | 7 | Overfitting Risk, Fit Status | Intermediate → final |
| Overfitting Risk, Fit Status | Fixed thresholds (0.20, 0.10, 0.50) | Calculated | 7 | Ranking | Final |
| Rank, Best per Classifier, Overfitting Check | Sorting rule | Calculated | 8 | Reporting | Final |
| Tuning - … sheets | Pivot of All Results | Copied/reshaped | 8 | Reporting | Final |
| Lambda, Epochs, Validation Search, Epoch Curves | Fine-tuning selection | Calculated | 9 | Final fine-tuned model | Intermediate |
| Model Info | Network definition | Provided by code | 9 | Documentation | Info |
| OLD …, BASE … | Base classifiers trained on Training 1 / Training 2 | Predicted, then calculated | 10 | Reference and meta inputs | Final / intermediate |
| META …, FIXED META … | Meta Logistic Regression on base probabilities | Predicted, then calculated | 10 | Reporting | Final |
| … Test2 Acc (N splits), … Test2 Mean, … minus … | Repeated draws | Calculated | 10 | Ranking (FIXED META Test2 Mean) | Final |
| Time (sec) | Clock during the run | Measured | 6–10 | Cost reporting | Info |

**One full trace example (patched AlexNet file, Logistic Regression, "Test Page Accuracy = 0.95"):**

```
dataset/done/A/page_1.jpg …                         (raw page, Step 1)
   → 18–20 patches of 224×224 (ink-ranked)          (Step 2b)
   → AlexNet FC7 → 4,096 numbers per patch          (Step 3)
   → page A/page_1 assigned to TEST (seed 42)       (Step 4, Train-Test Split sheet)
   → Scaler + PCA(64) + LR(C=0.001) trained on 3,176 training patches (Steps 5–6, Best Hyperparameters)
   → 40 probabilities for each test patch           (Step 7)
   → averaged over the page's patches → predicted writer for the page (Part 2.11)
   → compared with the true writer for all 40 test pages → 38 correct → 38/40 = 0.95
```

---

# Part 7 – Diagrams

## 7.1 Overall project architecture

```
                         ┌──────────────────────────────┐
                         │  dataset/done (200 pages,    │
                         │  40 writers × 5 pages)       │
                         └──────────────┬───────────────┘
                 ┌──────────────────────┴───────────────────────┐
                 ▼                                              ▼
       ┌────────────────────┐                        ┌────────────────────────┐
       │ 1_normal           │                        │ 2_patched              │
       │ whole page → 224²  │                        │ page → ~20 patches 224²│
       │ AlexNet FC7        │                        │ AlexNet / VGG16 /      │
       │ 17 classifiers ×4  │                        │ ResNet50 / MobileNetV2 │
       │ tunings            │                        │ / EfficientNet-B0      │
       │                    │                        │ 17 classifiers ×4 +    │
       │                    │                        │ page voting; AlexNet   │
       │                    │                        │ fine-tuning            │
       └─────────┬──────────┘                        └───────────┬────────────┘
                 │ features                                       │ features / fine-tuned model
                 └──────────────────────┬─────────────────────────┘
                                        ▼
                         ┌──────────────────────────────┐
                         │ 3_meta_model                 │
                         │ base model → probabilities → │
                         │ meta Logistic Regression     │
                         │ (META and FIXED META)        │
                         └──────────────────────────────┘
```

## 7.2 End-to-end pipeline

```
Raw pages ─► Preprocess (normal: pad+resize | patched: cut patches) ─► CNN features
   ─► Train/test split (by page) ─► Scaler + PCA ─► Classifier (Default / Grid / Random / Bayesian)
   ─► Predictions (patched: patch probabilities ─► page vote)
   ─► Metrics (accuracy, precision, recall, F1, ROC-AUC, confusion matrix, CV, gaps)
   ─► Fit status ─► Ranking ─► Excel workbooks
   ─► (3_meta_model) base probabilities ─► meta model ─► meta metrics ─► Excel workbooks
```

## 7.3 Data flow between steps

```
JPEG page ──► 224×224 image(s) ──► feature vector(s) [4096 / 2048 / 1280 numbers]
          ──► scaled + PCA vector [32–128 numbers]
          ──► 40 class probabilities (per image or per patch)
          ──► (patches) page probability = mean over patches
          ──► predicted writer ──► compared with true writer ──► metric values in Excel
```

## 7.4 Model processing workflow (one classifier, one tuning)

```
Training pages ─► Inner CV (4 folds) for each candidate setting
                     ├─ inner train acc, inner val acc ─► gap ─► Selection Score  (Search Logs)
                     └─ best score ─► chosen setting                           (Best Hyperparameters)
Chosen setting ─► retrain on all training pages
   ├─► training accuracy                                           (Training Accuracy)
   ├─► test predictions ─► accuracy, P/R/F1, AUC, confusion matrix (test columns, CM sheet)
   └─► 5-fold CV on all pages ─► CV train/val accuracy, std        (K-Fold / SKF / GKF / SGKF columns)
Gaps ─► Overfitting Risk + Fit Status ─► ranking                   (Best per Classifier)
```

## 7.5 Meta-model workflow

```
Training 1 (160) ──► OLD model ──► Testing 1 (40) ─────────────► OLD columns
Training 1 ─► Training 2 (128) + Testing 2 (32)
Training 2 ──► BASE model ──┬─► probs on Training 2 (in-sample)   ─► META inputs
                            ├─► probs on Training 2 (out-of-fold) ─► FIXED META inputs
                            ├─► probs on Testing 1 (40)           ─► both variants
                            └─► probs on Testing 2 (32)           ─► BASE columns + meta test inputs
Meta LR trained on 128 + 40 = 168 ──► tested on Testing 2 ──► META / FIXED META columns
Repeat with new Training 2 / Testing 2 draws (5 or 3) ──► "Test2 … (N splits)" columns
```

## 7.6 Folder tree with the Excel files

```
handwriting_biometric/
├── dataset/done/<writer>/page_N.jpg              (200 raw pages)
├── 1_normal/
│   ├── code/  features/  processed_images/
│   └── results/ml_classifiers_results.xlsx
├── 2_patched/
│   ├── code/  features/  processed_patches/  models/
│   └── results/
│       ├── ml_classifiers_patch_results_alexnet.xlsx
│       ├── ml_classifiers_patch_results_vgg16.xlsx
│       ├── ml_classifiers_patch_results_resnet50.xlsx
│       ├── ml_classifiers_patch_results_mobilenet.xlsx
│       ├── ml_classifiers_patch_results_efficientnet.xlsx
│       └── alexnet_finetune_results.xlsx
└── 3_meta_model/
    ├── code/
    ├── normal/results/ml_meta_model_normal_results.xlsx
    ├── patched/results/ml_meta_model_patched_results.xlsx
    ├── patched_vgg16/results/ml_meta_model_patched_vgg16_results.xlsx
    ├── patched_resnet50/results/ml_meta_model_patched_resnet50_results.xlsx
    ├── patched_mobilenet/results/ml_meta_model_patched_mobilenet_results.xlsx
    ├── patched_efficientnet/results/ml_meta_model_patched_efficientnet_results.xlsx
    └── patched_alexnet_finetune/results/ml_meta_model_patched_alexnet_finetune_results.xlsx
```

---

# Part 8 – Final summary, viva script, glossary and faculty questions

## 8.1 The complete pipeline in one flowchart

```
            ┌─────────────────────────────────────────────┐
            │ 200 handwritten pages, 40 writers × 5 pages  │
            └───────────────────────┬─────────────────────┘
                     ┌──────────────┴───────────────┐
              NORMAL │                              │ PATCHED
       pad + resize to 224×224               cut ~20 ink-rich 224×224 patches
                     │                              │
           AlexNet FC7 (4096)        AlexNet / VGG16 (4096), ResNet50 (2048),
                     │               MobileNetV2 / EfficientNet-B0 (1280)
                     │                              │
    split 160 / 40 (stratified)        split 160 / 40 pages (1 test page per writer)
                     │                              │
        Scaler + PCA + 17 classifiers × {Default, Grid, Random, Bayesian}
        (overfitting-aware selection by inner CV)   │   + AlexNet last-layer fine-tuning
                     │                              │      (L1/L2, augmentation)
          predict writer per page        predict per patch → average per page (vote)
                     │                              │
        metrics + CV + gaps + fit status + ranking → Excel (1_normal, 2_patched)
                     └──────────────┬───────────────┘
                                    ▼
          3_meta_model: Training 1/Testing 1/Training 2/Testing 2,
          BASE model → 40 probabilities → meta Logistic Regression
          (META and FIXED META) → metrics over repeated draws → Excel
```

## 8.2 Tree of all headings

```
Project Explained
├── 1 Project overview
│   ├── What / problem / need / objective
│   ├── Inputs and outputs
│   ├── Real-world example
│   └── Normal, Patched, Meta Model
├── 2 Concepts
│   ├── ML, labels, train/test, stratified & grouped split, leakage
│   ├── Images, preprocessing, normalisation
│   ├── CNNs, transfer learning, FC7, ReLU, pooling, 5 CNNs
│   ├── StandardScaler, PCA, pipeline
│   ├── 17 classifiers
│   ├── Hyperparameters, 4 tuning strategies, Selection Score
│   ├── Cross-validation (K-Fold, SKF, GKF, SGKF, OOF)
│   ├── Overfitting / underfitting / gap rules
│   ├── Metrics (accuracy, precision, recall, F1, ROC, AUC, OvR, loss, softmax)
│   ├── Page voting
│   ├── Fine-tuning (epochs, Adam, L1/L2, augmentation)
│   └── Meta model (base, meta, OLD, BASE, META, FIXED META, repeats)
├── 3 Pipeline steps 1–10
├── 4 Folders: 1_normal, 2_patched, 3_meta_model
├── 5 Excel files (Layouts A–E, every sheet and column)
├── 6 Data tracing
├── 7 Diagrams
└── 8 Summary, viva, glossary, questions
```

## 8.3 Glossary

| Term | Full form / meaning |
|---|---|
| Accuracy | Correct predictions ÷ total predictions |
| Adam | Adaptive Moment Estimation, an optimiser for training neural networks |
| AdaBoost | Adaptive Boosting |
| AlexNet | 8-layer CNN by Alex Krizhevsky (2012) |
| AUC | Area Under the (ROC) Curve |
| Augmentation | Creating altered copies of training images |
| Base model | First-level model in the meta scheme |
| BASE | Base model trained on Training 2, tested on Testing 2 |
| Bayesian Optimization | Search that uses past results to pick the next setting (here Optuna TPE) |
| CatBoost | Categorical Boosting library |
| CM | Confusion Matrix |
| CNN | Convolutional Neural Network |
| CV | Cross-Validation |
| Default | Library default hyperparameters (no search) |
| EfficientNet-B0 | Efficient Network, smallest (B0) version |
| Epoch | One full pass over the training data |
| FAC / FACULTY | The META variant (faculty's scheme) |
| FC6/FC7/FC8 | Fully Connected layers 6, 7, 8 |
| Feature vector | List of numbers describing an image |
| F1-score | Harmonic mean of precision and recall |
| FIX / FIXED META | Meta variant with out-of-fold Training 2 inputs |
| Fit Status | OVERFITTING / UNDERFITTING / GOOD FIT (moderate gap) / GOOD FIT |
| Gap | Training accuracy − test/validation accuracy |
| GKF | Group K-Fold |
| GPU | Graphics Processing Unit |
| Grid Search | Tries every combination from a list |
| HistGradientBoosting | Histogram-based Gradient Boosting (scikit-learn) |
| Hyperparameter | Setting chosen before training |
| ImageNet | 1.2-million-photo, 1,000-class image dataset used for pre-training |
| Inner CV | Cross-validation inside the training set used for tuning |
| KNN | K-Nearest Neighbours |
| L1 / L2 | Penalties λΣ\|w\| and λΣw² on weights |
| Lambda (λ) | Penalty strength |
| LDA | Linear Discriminant Analysis |
| Leakage | Test information influencing training |
| LightGBM | Light Gradient Boosting Machine |
| Loss | Training error measure (cross-entropy here) |
| LR | Logistic Regression |
| Macro | Average over classes, each class weighted equally |
| META | Meta model with in-sample Training 2 inputs (FACULTY variant) |
| Meta model | Second-level model learning from base probabilities |
| MLP | Multi-Layer Perceptron |
| MobileNetV2 | Mobile Network version 2 |
| OLD | Single model trained on Training 1, tested on Testing 1 |
| OOF | Out-Of-Fold (predictions from a model that did not see the sample) |
| Optuna / TPE | Optimisation library / Tree-structured Parzen Estimator |
| OvR | One-vs-Rest |
| Page level | Result after voting over a page's patches |
| Patch | 224 × 224 square cut from a page |
| Patch level | Result for each patch on its own |
| PCA | Principal Component Analysis |
| Precision | TP ÷ (TP + FP) |
| Random Search | Tries random settings from ranges |
| Recall | TP ÷ (TP + FN) |
| ReLU | Rectified Linear Unit, max(0, x) |
| ResNet50 | Residual Network with 50 layers |
| ROC | Receiver Operating Characteristic |
| SGKF | Stratified Group K-Fold |
| SKF | Stratified K-Fold |
| Softmax | Converts scores to probabilities summing to 1 |
| Stacking | Ensemble with a learned combiner |
| Std | Standard deviation |
| StandardScaler | Rescale features to mean 0, std 1 |
| SVM | Support Vector Machine |
| Testing 1 / Testing 2 / Training 1 / Training 2 | The meta-scheme splits (40 / 32 / 160 / 128 pages) |
| TP / FP / FN | True Positive / False Positive / False Negative |
| VGG16 | Visual Geometry Group 16-layer network |
| Voting | Ensemble that averages members' probabilities |
| XGBoost | eXtreme Gradient Boosting |

## 8.4 Step-by-step explanation for your faculty

1. **Goal:** identify which of 40 writers wrote a handwritten page.
2. **Data:** 200 scanned pages, 5 per writer, labels A–AN.
3. **Normal route (`1_normal`):** each page is padded and resized to 224 × 224, described by 4,096 AlexNet FC7
   numbers, and classified.
4. **Patched route (`2_patched`):** each page is cut into about 20 handwriting patches at full resolution (ruled
   lines removed before measuring ink), each patch is described by a pre-trained CNN (five different CNNs), and
   the page's writer is decided by averaging the patch probabilities.
5. **Fair evaluation:** 80:20 split by page (4 training pages and 1 test page per writer); every
   cross-validation is grouped by page so no page is on both sides.
6. **Classifiers:** 17 algorithms (linear, distance, trees, boosting, voting, stacking, SVM, Naive Bayes, MLP),
   each with default settings and tuned by Grid, Random and Bayesian search.
7. **Overfitting control:** tuning prefers settings whose inner train-validation gap is ≤ 0.15; every result is
   labelled OVERFITTING (gap > 0.20), UNDERFITTING (training accuracy < 0.50) or GOOD FIT.
8. **Metrics:** accuracy, macro precision, recall and F1, ROC-AUC, confusion matrices, 5-fold CV, training
   accuracy and the gap, at patch and page level.
9. **Fine-tuning:** AlexNet's last layer is replaced and trained with L1/L2 regularisation and augmentation;
   λ and epochs are chosen on validation pages.
10. **Meta model (`3_meta_model`):** following the faculty's scheme, a base model trained on Training 2
    produces 40 probabilities per page; a Logistic Regression meta model learns from Training 2 + Testing 1
    predictions and is tested on Testing 2, in two variants (META with in-sample inputs, FIXED META with
    out-of-fold inputs), repeated over several random draws.
11. **Outputs:** one Excel workbook per experiment with every metric, the confusion matrices, the split and the
    settings.

## 8.5 Two-to-three-minute viva explanation

> "My project is writer identification: given a handwritten page, the system decides which of 40 people wrote
> it. The dataset has 200 scanned pages, five per writer.
>
> I use transfer learning: CNNs pre-trained on ImageNet turn an image into a feature vector, for example
> AlexNet's FC7 layer gives 4,096 numbers. I then train classical machine-learning classifiers on these
> features.
>
> The project has three parts. In *1_normal*, each whole page is padded and resized to 224×224 and gives one
> feature vector. In *2_patched*, each page is cut into about 20 handwriting patches of 224×224 at full
> resolution, after removing the printed ruled lines when measuring ink. Each patch is classified, and the
> page's writer is the one with the highest average probability over its patches. Here I used five CNNs:
> AlexNet, VGG16, ResNet50, MobileNetV2 and EfficientNet-B0. I also fine-tuned AlexNet's last layer with L1 or
> L2 regularisation and data augmentation. In *3_meta_model*, I implemented the base-plus-meta scheme: a base
> model trained on Training 2 produces writer probabilities, and a Logistic Regression meta model learns from
> those probabilities on Training 2 plus Testing 1 and is tested on Testing 2. I ran two versions, one with
> in-sample Training 2 predictions and a fixed one with out-of-fold predictions, and repeated the split several
> times.
>
> For every experiment I compare 17 classifiers, each with default settings and tuned by Grid, Random and
> Bayesian search. The split is always by page so no page appears in training and testing, and the tuning
> prefers settings with a small train-validation gap. Every result is labelled as overfitting, underfitting or
> good fit using fixed thresholds, and I report accuracy, macro precision, recall, F1, ROC-AUC, confusion
> matrices and five-fold cross-validation at both patch and page level. All results are stored in Excel
> workbooks, one per experiment."

## 8.6 Questions faculty may ask, with answers

1. **Why use a pre-trained CNN instead of training one?**
   With only 200 pages (5 per writer) a CNN trained from scratch would memorise the data. A network pre-trained
   on 1.2 million ImageNet images already extracts useful visual patterns (strokes, curves, textures).

2. **What is FC7 and why "no ReLU"?**
   FC7 is AlexNet's (and VGG16's) second-to-last fully connected layer with 4,096 outputs. "No ReLU" means the
   values are taken before the ReLU, so negative values are kept and the description is more detailed.

3. **Why 224 × 224?**
   It is the input size the pre-trained CNNs expect.

4. **What is a patch and why use patches?**
   A 224 × 224 square cut from the full-resolution page. Patches keep the strokes at their real size and give
   about 20 samples per page instead of one.

5. **How do you avoid ruled lines being treated as handwriting?**
   Long horizontal dark runs (≥ 61 pixels) are detected and removed before measuring the ink share of each
   square; only squares with at least 1% handwriting ink are kept.

6. **How is the page's writer decided from patches?**
   Each patch gets 40 probabilities; they are averaged over the page's patches and the highest average wins.

7. **Why split by page?**
   Patches of the same page share pen, paper and lighting. If they were in both sets, the model could match the
   page rather than the writer (data leakage), so all patches of a page stay on one side.

8. **What do Precision, Recall and F1 (Macro) mean?**
   Precision = TP/(TP+FP), Recall = TP/(TP+FN), F1 = 2PR/(P+R), each computed per writer and then averaged so
   every writer counts equally.

9. **Why can ROC-AUC be high when accuracy is lower?**
   AUC measures how well the true writer is ranked above others. A model can rank the correct writer 2nd (good
   AUC) without ranking it 1st (no accuracy credit).

10. **What are Grid, Random and Bayesian search?**
    Grid tries every combination of a list; Random tries random settings from ranges; Bayesian (Optuna TPE)
    uses previous results to choose promising settings.

11. **How do you define overfitting and underfitting?**
    Gap = training accuracy − test (or CV validation) accuracy. Gap > 0.20 = overfitting; otherwise training
    accuracy < 0.50 = underfitting; otherwise good fit (moderate gap if the gap is 0.10–0.20).

12. **What is the Selection Score?**
    The tuning criterion: among settings whose inner train-validation gap ≤ 0.15, the highest validation
    accuracy wins; settings above the gap are placed below all of those.

13. **What is the difference between K-Fold, Stratified K-Fold, Group K-Fold and Stratified Group K-Fold?**
    K-Fold: random folds. Stratified: each fold keeps every writer's share. Group: all patches of a page in one
    fold. Stratified Group: both.

14. **What is the meta model and what are Training 1/2 and Testing 1/2?**
    200 pages → Training 1 (160) + Testing 1 (40); Training 1 → Training 2 (128) + Testing 2 (32). The base
    model trains on Training 2; the meta Logistic Regression trains on the base model's 40 probabilities for
    Training 2 + Testing 1 (168) and is tested on Testing 2 (32).

15. **What is the difference between META and FIXED META?**
    META uses the base model's predictions on its own Training 2 pages (the pages it was trained on, so they are
    over-confident). FIXED META uses out-of-fold predictions for Training 2 (3-fold CV inside Training 2), which
    resemble predictions on new pages. Testing 1 and Testing 2 inputs are identical in both.

16. **Why repeat the Training 2/Testing 2 draw?**
    Testing 2 has only 32 pages, so one draw is noisy; the mean ± std over 5 (normal) or 3 (patched) draws is
    more reliable.

17. **What does fine-tuning change in AlexNet?**
    Only the last layer (4,096 → 40 writers, 163,880 trainable numbers); all earlier layers stay frozen. L1 or L2
    penalties and augmentation reduce overfitting; λ and the number of epochs are chosen on validation pages
    from the training set.

18. **Why are Scaler and PCA inside the pipeline?**
    So they are learned only from the training part of each split or fold; fitting them on all data would leak
    test information.

19. **What is the chance level?**
    1/40 = 0.025 (2.5%) for random guessing among 40 writers.

20. **Why so many classifiers?**
    Different algorithms make different assumptions (linear boundaries, distances, trees, boosting, ensembles);
    measuring all 17 under the same protocol shows which assumptions suit these features.
