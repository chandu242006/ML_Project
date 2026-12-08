# Handwriting Biometrics Lab — Interactive Demo

An animated, interactive demo of the project's **real** pipeline, with two methods in two tabs:

| Tab | Question it answers | Answer the app gives |
|---|---|---|
| **Identify the writer** | *Who wrote this page?* (closed set, 40 known writers) | "Written by Writer X", with the mean probability, how many of the 20 patches voted X, the top-6 writers, and ✔/✘ when the page is from the dataset |
| **Compare two pages** | *Were these two pages written by the same person?* (works for writers never seen in training) | "SAME WRITER" or "DIFFERENT WRITERS", with the cosine similarity against the threshold, how borderline the decision is, and ✔/✘ when both pages are from the dataset |

## Run it

From the `handwriting_biometric` folder:

```bash
venv/Scripts/python.exe demo_app/server.py
```

Wait for `Ready on cuda …` (the first start takes about a minute; the very first start also trains the verifier once),
then open **http://localhost:8765** in Chrome or Edge. No extra packages are needed.

## What it uses (nothing is faked)

| Part | Source |
|---|---|
| Patch rules (ink threshold, ruled-line removal, 3% border, 224 × 224 grid, 20 most handwritten patches) | `2_patched/code/extract_alexnet_patches.py` (imported, not copied) |
| Preprocessing | ToTensor + ImageNet Normalize, no resizing |
| Features | pre-trained AlexNet up to FC7, no ReLU (4,096 values) |
| **Identify** classifier | StandardScaler → PCA 64 → Logistic Regression (C = 0.001), trained on the 160 training pages (`model_store.py`). Page decision = mean of the patches' probabilities; majority voting shown for comparison. 38/40 unseen test pages correct. |
| **Compare** verifier | StandardScaler → PCA 256 → LDA (shrinkage), trained on 30 writers (`verify_store.py` → `model/verifier.joblib`). Page fingerprint = mean of the unit patch fingerprints; SAME if cosine ≥ 0.477 (the equal-error threshold). Tested on 10 writers never seen (AD AE AG C E L O S X Z): ROC-AUC 0.960, EER 11.9%, FAR 7.2%, FRR 17.0%. |

## How the animation stays honest

- `POST /api/process` (Identify) and `POST /api/compare` (Compare) stream one line per **finished** stage.
- A story step / lane chip is shown only after its data has arrived; until then it says "computing".
- Uploaded copies of dataset pages are recognised (test page = fair test, training page = flagged).
- In Compare, a writer that the verifier saw in training is flagged; the picker offers only unseen writers' pages.

## Look and motion

"Neon constellation" — near-black with violet / blue / green glows; a drifting constellation network behind the page
(violet → blue → cyan → green, white points) that gathers around the cursor, faint binary digits and data squares; a
header web of breathing rings woven from thin white strands with cyan HUD tags (real model settings); cyan accents,
dark-glass panels, Century Gothic headings, green / coral for same vs different. Motion: a story list beside a desk — ink-bloom reveals, the grid drawing itself, patch
cards dealt and flipped, tokens dropping onto a ballot board, a rubber-stamp verdict; in Compare, progress lanes, a
gauge needle, a fingerprint map, a patch × patch heatmap and the score histogram of unseen writers.

Neural-network animation (`static/nn.js`): in step 6 the desk shows each patch passing through AlexNet → FC7 → PCA →
Logistic Regression; its card flips and its vote token drops when it reaches the 40 writer outputs. Hovering a card
replays that patch; the patch pop-up has the same animation. Layer sizes, FC7, PCA and output values are real; the conv-layer
activations are illustrative. A faded network runs behind the whole page and glows brighter while AlexNet is working.

## Files

| File | Role |
|---|---|
| `server.py` | local web server and API (standard library only) |
| `pipeline.py` | stage-by-stage processing, identification, fingerprints and comparison |
| `model_store.py` | trains / loads the identification model (`model/writer_model.joblib`) |
| `verify_store.py` | trains / loads the verifier (`model/verifier.joblib`) on 30 writers, tests on 10 unseen |
| `static/index.html`, `styles.css`, `app.js` | the interface |

## Before presenting — test checklist

1. **Identify**: *Pick unseen test pages* → `AB/page_4` (✔ AB), `AC/page_3` (✔ with few votes), `AG/page_4` (✘, honest failure).
   Try Auto-tell, ← / →, the pace slider, clicking a step, clicking a flipped card, and the same-writer switch.
2. Add a `.txt` file or a broken image — it is skipped, the others continue.
3. **Compare**: `AD/page_1` vs `AD/page_3` → SAME (0.88); `AD/page_1` vs `C/page_2` → DIFFERENT (0.00);
   `E/page_2` vs `E/page_5` → DIFFERENT although same writer (0.41, an honest false rejection near the threshold).
4. Hover the heatmap to see which two patches each cell compares.

## Limitations (also shown in the app)

- Identify is closed set: a page by anyone else is still assigned to one of the 40 writers. Compare has no such limit.
- Nothing is learned from uploaded pages.
- Best on pages like the dataset: handwriting on ruled paper, photographed upright.
