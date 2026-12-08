# Team speeches — Handwriting Biometrics

Same text as the speaker notes in `Team_Presentation_Handwriting_Biometrics_v2.pptx`.
Each content slide is about 1.5–2 minutes (≈15–18 minutes in total plus questions). Replace the [brackets] with your names.

---

## Speaker 1

### Slide 1: Title

[Speaker 1 opens]
Good morning everyone. We are team [team name], and our project is Handwriting Biometrics: who wrote this page?
In simple words, we teach a computer to recognise a person from their handwriting, the same way an expert compares handwriting in a document.
I will introduce the problem and our idea, my teammate will explain how the system works, and our third member will present the results, a live demo and our conclusions.

### Slide 2: Introduction

Biometrics means recognising a person from something they are or something they do. Fingerprints and faces are physical traits; handwriting is a behavioural trait — it comes from the way we have learned to move the pen.
Every writer has a personal style: the slant of the letters, the shape of each character, how hard and how fast the pen moves, and the spacing between words. These habits are hard to copy and stay fairly stable over time.
That is why handwriting is used in practice: forensic experts compare handwriting in disputed documents, banks check handwritten cheques and forms, exam boards look for answer scripts written by another person, and archives try to find who wrote old manuscripts.
Doing this by hand is slow and depends on the expert. Our goal was to automate it with machine learning.

### Slide 3: Idea of the project

Our project answers two questions. The first is identification: given one page, which of the 40 known writers wrote it? The second is verification: given two pages, were they written by the same person?
The key idea of the project is shown in this flow. A full page is about 1,200 by 1,600 pixels. If we shrink the whole page to the 224 by 224 input of a neural network, every pen stroke becomes one pixel thin and the style is lost.
So instead we cut the page into small squares of 224 by 224 pixels at full resolution. A pre-trained neural network describes each square, a classifier guesses the writer of each square, and finally the squares of a page vote together for one writer.
This gives us many more training samples and keeps the real shape of the handwriting.

### Slide 4: Dataset & objectives

Here is our data. We have 40 writers, and each writer wrote 5 pages, so 200 pages in total, photographed on ruled paper.
Five pages per writer is very little data for machine learning — that is exactly why the patch idea matters, as my teammate will show.
Our objectives were: first, build a complete pipeline from a raw page to a decision; second, compare many feature extractors and classifiers fairly; third, test honestly, without data leakage and without overfitting; fourth, add a verification method for writers the system has never seen; and finally, make the whole thing visible in a live web demo.
I now hand over to [Speaker 2], who will explain how the system works.

---

## Speaker 2

### Slide 5: Method 1 — page to patches

Thank you. I will explain the method in three steps, starting with how a page becomes patches.
On the left is a real page with our grid of 224 by 224 squares. We skip a 3 percent border, remove the printed ruled lines so they are not counted as handwriting, and then keep the 20 squares that contain the most ink. Green squares are kept, red ones are almost empty and are rejected.
The five hexagons on the right are these steps in order. Because we never shrink the page, the patches keep the handwriting at its real size, so the network sees the letter shapes and the stroke style.
From 200 pages we get 3,974 patches, about 99 per writer instead of 5. That is roughly twenty times more training data.

### Slide 6: Method 2 — features & classifiers

Next, each patch must become numbers that a classifier can use. We use convolutional neural networks pre-trained on ImageNet and keep them frozen — we do not retrain them, we only use them as feature extractors.
We compared five networks: AlexNet, VGG16, MobileNetV2, ResNet50 and EfficientNet. For AlexNet we take the FC7 layer, which gives 4,096 numbers per patch.
These features are standardised, reduced with PCA to between 32 and 128 components, and then classified. We tried 17 classifiers — from Logistic Regression and LDA to Random Forest, XGBoost, SVM, a neural network and stacking — each with four tuning methods: default settings, grid search, random search and Bayesian optimisation.
A very important detail: we split the data by page, 4 pages per writer for training and 1 for testing. All patches of a page stay on the same side, so the test pages are completely unseen. Otherwise the model would just recognise the page, not the writer.

### Slide 7: Method 3 — page decision

The classifier gives, for every patch, 40 probabilities — one per writer — and the highest one is that patch's vote.
On its own, one patch is right only 62.8 percent of the time, because a small square contains just a few words.
But a page has about 20 patches. If we let each patch vote, the page is correct 92.5 percent of the time. If we average the 40 probabilities over all patches, the page is correct 95 percent of the time — 38 out of 40 unseen test pages.
The diagram shows a real test page, writer AB: after averaging, AB clearly wins with 0.253, far ahead of the next writer AE at 0.085. The reason this works is simple: correct patches agree on the same writer, while the wrong patches scatter over many different writers.
Now [Speaker 3] will present our results.

---

## Speaker 3

### Slide 8: Results

Thank you. This chart shows the page accuracy on the 40 unseen test pages for the best classifier of each network.
AlexNet with Logistic Regression is the best at 95 percent, followed by MobileNetV2 at 92.5 percent, and the other three networks at 87.5 percent.
Because 40 test pages is a small number, we also used stratified group 5-fold cross-validation, where every page is tested once; AlexNet reaches 92 percent there, so the result is stable. Its ROC-AUC is 0.97.
We checked overfitting by comparing training and test accuracy, and the best models are a good fit.
We also built a meta model, a second model trained on the first model's probabilities. Its correct, out-of-fold version reached up to 94.8 percent, but on only 32 test pages the gain is within noise, so we keep the simpler patch model.

### Slide 9: Verification & live demo

Identification only works for the 40 known writers. So we added a second method: verification, which answers whether two pages come from the same writer — even for people the system has never seen.
We trained it on 30 writers and kept 10 writers completely hidden. Each page becomes a fingerprint vector, the average of its patch fingerprints, and two pages are called the same writer when the cosine similarity of their fingerprints is above a threshold.
On the 10 unseen writers, over 1,225 page pairs, the ROC-AUC is 0.96 and the equal error rate is 11.9 percent: 7.2 percent of different-writer pairs are wrongly accepted and 17 percent of same-writer pairs are wrongly rejected.
Finally, we built a live web demo with two tabs, Identify and Compare. It runs the real model and animates every step — the patches, the neural network and the vote — and it shows its honest mistakes too.

### Slide 10: Conclusion & references

To conclude: cutting each page into full-resolution patches and combining their votes gives reliable writer identification — 95 percent on unseen test pages and 92 percent in cross-validation — and our verification method also works for new writers.
We also want to be honest about the limits. The test set is small. Each writer probably used the same pen, paper and camera, which may help the model. Identification only knows 40 writers. And we tried many models, so we report the cross-validated result next to the test result.
In the future we would like a larger dataset with different pens and papers, fine-tuning the network on handwriting, and testing on public benchmarks.
The references at the bottom are the main papers and tools our work is built on. Thank you.

---

## All

### Slide 11: Thank you / questions

[All three speakers]
Thank you for your attention. We are happy to answer your questions, and we can also show the live demo again with any page you choose.
