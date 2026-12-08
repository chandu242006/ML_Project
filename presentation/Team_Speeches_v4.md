# Team speeches — Handwriting Biometrics (research journey, v4)

Same text as the speaker notes in `Team_Presentation_Handwriting_Biometrics_v4.pptx`.
About 1–1.5 minutes per slide (≈30 minutes plus questions). Replace the [brackets] with your names.

---

## Opening (all)

### Slide 1: Title

[All — Speaker 1 opens] Good morning everyone. We are [names], and our project is Handwriting Biometrics: given a page of handwriting, can a computer tell who wrote it? Today we will not only show the final result — we will walk you through the whole research journey: the first idea that failed, the change that made it work, how we tested it honestly, and what we built on top of it. [Speaker 1] starts with the problem and the data, [Speaker 2] follows one real page through our method and shows the results, and [Speaker 3] covers the meta model, verification, lessons and conclusion.

---

## Speaker 1 — journey, problem, data, era 1

### Slide 2: The journey at a glance

[Speaker 1] This is the whole journey on one slide. We started with a dataset of 200 pages from 40 writers. Our first attempt — Era 1 — used the whole page as one sample, and it only reached about 70% and overfitted badly. Era 2 changed what one sample is: we cut each page into full-resolution patches, ran a large search over five CNNs, seventeen classifiers and four tuning methods, and let the patches of a page vote. That gave 95% on unseen pages. In Era 3 we went beyond identification: a meta model on top, and verification of writers the system has never seen, with a live demo. Keep this map in mind — every following slide is one stop on it.

### Slide 3: The problem

[Speaker 1] So what exactly is hard here? First, data: we have only five pages per writer — 200 pages for 40 classes, far too few to train a deep network from scratch. Second, size: a page is about 1,190 by 1,600 pixels, but the CNNs we use expect 224 by 224. Third, the writer's style is not in the words — it is in small details: slant, letter shapes, stroke thickness. Fourth, it is easy to fool yourself: if pieces of the same page end up in both training and testing, the model just recognises the page, and the score looks much better than it really is. Our whole method is designed around these four problems.

### Slide 4: Research gap & what is new

[Speaker 1] Looking at the usual approach, we saw three gaps. One: the page is simply shrunk to fit the CNN, and the strokes become about one pixel thin — the style is gone. Two: when people do cut pages into pieces, they often split the pieces randomly, so pieces of one page leak into the test set. Three: one model, one score — no fair comparison and no check for overfitting. On the right are our three answers: full-resolution 224 by 224 patches; a split by page with stratified group cross-validation; and a systematic comparison of 5 CNNs, 17 classifiers and 4 tuning methods, each checked with a clear fit rule.

### Slide 5: Dataset

[Speaker 1] Here is our data. 40 writers, folders A to AN, five pages each — 200 pages in total, about 1,190 by 1,600 pixels, handwriting on ruled paper. These five are real pages from the dataset. You can see how different the writers are — some write large and round, some small and slanted — but also that the paper, the ruled lines and the lighting are similar, which is why the model has to learn the handwriting itself. One honest note: each writer used one pen, one kind of paper and one camera, so the task is easier than real forensic work. We come back to that in the limitations.

### Slide 6: Era 1 — whole page

[Speaker 1] Era 1 — our first attempt. The simplest idea: treat every page as one sample. We padded each page to a square, resized it to 224 by 224, passed it through a pre-trained AlexNet and took the 4,096 numbers from the FC7 layer as the page's description. Then we trained 17 different classifiers on the 160 training pages. Let us see how that went.

### Slide 7: Whole-page baseline

[Speaker 1] It did not go well. On the left is the page as the network saw it: squeezed to 224 by 224, the handwriting turns into grey texture — you cannot read a single letter, and the pen strokes are about one pixel thin. The chart shows the test accuracy of all 17 classifiers: the best, the voting ensemble, reached only 70%, and many were far below. At the same time training accuracy was 100% — a clear case of overfitting: with only 160 samples for 40 writers, the models memorised the training pages instead of learning the style. Two problems, then: too few samples, and the style destroyed by shrinking. Era 2 attacks both at once.

### Slide 8: Era 2 — patches

[Speaker 1, handing over] Era 2 is the idea that made the project work: do not shrink the page — cut it. Every page becomes about twenty squares of 224 by 224 pixels at full resolution, so the strokes keep their real size, we get about twenty times more training samples, and at the end every patch votes for a writer. [Speaker 2] will now walk you through it with one real page.

---

## Speaker 2 — one page start to finish, protocol, results

### Slide 9: One page 1/3 — page to patches

[Speaker 2] Thank you. To make the method concrete we follow one real test page from start to finish: page 4 of writer AB. Step one is cutting. We lay a grid of 224 by 224 squares over the page at its full size — no shrinking. We skip a 3% border, because page edges and scan shadows are not handwriting. Printed ruled lines are removed before we measure how much ink a square contains. Then we rank the squares by ink and keep the 20 most-inked ones, with a minimum of 1% ink. On this page you can see the result: the sky-blue squares are kept, and the red row — very faint pencil — has too little ink and is dropped. Over the whole dataset this gives 3,974 patches.

### Slide 10: One page 2/3 — one patch to probabilities

[Speaker 2] Step two follows one patch — the yellow square. The patch goes through AlexNet, pre-trained on ImageNet and frozen; from layer FC7 we take 4,096 numbers that describe the stroke shapes. We standardise them, reduce them with PCA to 64 components, and Logistic Regression turns them into 40 probabilities, one per writer. For this patch the answer is good: AB with 64%, and the next writer, AE, has only 6%. But be careful — a single patch is not reliable. Over all 798 test patches only 62.8% are right on their own. That is why we never decide from one patch.

### Slide 11: One page 3/3 — twenty patches vote

[Speaker 2] Step three: all twenty patches of the page decide together. Here are the twenty patches with the writer each one voted for. Ten of them — the blue ones — say AB; the other ten are spread over seven different writers: X twice, AE twice, AH twice, and four single votes. That is the key effect: correct patches agree with each other, wrong patches scatter. So both decision rules pick AB — the majority vote with 10 of 20, and the average probability with 0.253, three times more than the next writer AE at 0.085. We use the average, because it also uses how confident each patch is.

### Slide 12: Testing protocol

[Speaker 2] Before we show results, how did we test? The strip at the top is the whole dataset: 40 writers in columns, 5 pages each in rows. Blue pages are for training, yellow ones are test pages — exactly one page per writer, 40 pages with 798 patches. All patches of a page are always on the same side, so the model can never have seen any part of a test page. In addition we use stratified group 5-fold cross-validation, where every page is tested exactly once and every fold contains all writers. Hyperparameters are tuned only inside the training pages, and we label every model with a fit rule based on the gap between training and test accuracy.

### Slide 13: 17-classifier sweep

[Speaker 2] This chart is the moment the idea paid off. For each of the 17 classifiers, grey is the test page accuracy with the whole page, and blue is the accuracy with patches — same AlexNet features, same test pages. Every single classifier improved. Logistic Regression went from 62.5% to 95%. Gradient Boosting, which was almost useless on whole pages with 17.5%, jumped to 92.5%. So the improvement does not come from one lucky model — it comes from changing what one sample is.

### Slide 14: Headline result

[Speaker 2] Our headline result: AlexNet features with Logistic Regression identify the writer of 95% of unseen pages — 38 of 40. Cross-validated over all 200 pages the accuracy is 92%, so the 95% is not a lucky split. The ROC-AUC on patches is 0.971, and the gap between training and test accuracy is only 5 percentage points — a good fit, no overfitting. The confusion matrix in the middle shows the 40 by 40 writers: almost everything lies on the diagonal. The table on the right lists the top four models — LDA ties with Logistic Regression, so simple linear models work best on this small dataset.

### Slide 15: Learning curve

[Speaker 2] How much does the amount of data matter? We retrained the model with one, two, three and four training pages per writer and always tested on the same 40 pages. With one page per writer the page accuracy is 72.5%; with two, 87.5%; with three, 90%; with four, 95%. The patch accuracy grows the same way. And the curve is still rising at four pages — so more handwriting per writer would very likely improve the system further.

### Slide 16: Five CNNs

[Speaker 2] Finally, was AlexNet a lucky choice? We repeated the whole search with five frozen ImageNet networks: AlexNet, VGG16, MobileNetV2, ResNet50 and EfficientNet-B0. For each, the chart shows the best classifier's accuracy on the test pages and in cross-validation. AlexNet and MobileNetV2 are best, both at 92% cross-validated, and all five reach at least 87.5% on the test pages — so the patch idea works with any backbone. AlexNet wins on the test pages, so it is our final model. [Speaker 3] will now take you beyond identification.

---

## Speaker 3 — beyond, lessons, conclusion

### Slide 17: Era 3 — beyond

[Speaker 3] Thank you. Era 3 asks two new questions. First: can a second model, trained on the answers of the first one, do better? That is the meta model. Second: can we decide whether two pages come from the same writer — even for people the system has never seen? That is verification. And we wrapped everything into a live web demo.

### Slide 18: Meta model

[Speaker 3] The meta model follows our faculty's blending scheme, shown on the left. The 200 pages are split into Training 1 with 160 pages and Testing 1 with 40. Training 1 is split again: the base model trains on Training 2, 128 pages, and Testing 2, 32 pages, is kept for the final test. The meta model — Logistic Regression — learns from the base model's 40 writer probabilities per page. We built two versions: the scheme as specified, and a FIXED version that uses out-of-fold predictions so the meta model never learns from answers the base model has already memorised. The chart shows the results for all five CNNs. The FIXED meta model helps a little in most runs, up to 94.8%. But on only 32 pages one page is 3%, so these differences are within noise — and we keep the simpler model as our headline.

### Slide 19: Verification & live demo

[Speaker 3] Verification answers a different question: were these two pages written by the same person? We turn each page into a fingerprint — the average of its patch features after scaling, PCA and LDA — and compare two fingerprints with cosine similarity. If the similarity is at least 0.477, we say: same writer. The important part: we trained this on 30 writers only and tested it on the other 10, who were never seen — 1,225 page pairs. The ROC-AUC is 0.960 and the equal error rate 11.9%. Only 7.2% of different-writer pairs are accepted, and 17% of same-writer pairs are rejected. Everything is in our live web demo, which runs the real model step by step.

### Slide 20: How we measure

[Speaker 3] A short word on how we measure, because each number answers a different question. Accuracy is the share of correct answers — 95% for pages and 62.8% for single patches. Macro F1 balances precision and recall over all 40 writers, so a model cannot look good by ignoring hard writers. ROC-AUC tells how well the true writer is ranked above all others — 1 would be perfect, we have 0.971. And for verification we report the equal error rate, where false accepts equal false rejects — 11.9% — together with the false accept and false reject rates.

### Slide 21: Lessons learned

[Speaker 3] What did this project teach us? First: what one sample is matters more than which model you pick — the same features and classifier went from 70% to 95%. Second: many weak voters make a strong decision — 63% per patch becomes 95% per page. Third: split by page, or your score lies. Fourth: on small data, simple models win — Logistic Regression and LDA beat boosting and neural networks. And fifth: check the fit, not just the score — our gap rule flagged AdaBoost as overfitting even where its numbers looked acceptable.

### Slide 22: Achievements

[Speaker 3] Here is what we achieved. 95% writer identification on unseen pages, and 92% in cross-validation over the whole dataset. We compared 340 configurations — five CNNs, seventeen classifiers, four tuning methods — all under the same honest protocol. We created 3,974 full-resolution handwriting patches from 200 pages. Our verification works for writers never seen in training, with an AUC of 0.96. And everything runs in a live web demo.

### Slide 23: Photograph to prediction

[Speaker 3] To put it all together, this is what happens when you give our system a new photograph. One: the page is photographed. Two: it is cut into about twenty full-resolution patches with the most handwriting. Three: AlexNet describes each patch with 4,096 numbers, which are scaled and reduced to 64 by PCA. Four: Logistic Regression gives 40 writer probabilities for every patch. Five: the probabilities are averaged over the page, and the writer with the highest average is the answer — here, AB.

### Slide 24: Conclusion

[Speaker 3] To conclude. Our strengths: 95% of unseen pages identified, 92% cross-validated, verification that works for new writers, and an honest split by page. Our limitations: the test set is small, every writer used the same pen, paper and camera, the identification is closed-set with 40 known writers, and the best model was picked from many. Next we would collect more writers and conditions, fine-tune the CNN on handwriting, and test on public benchmarks. The one sentence to remember: cutting the page into full-resolution patches and letting them vote turned a 70% idea into a 95% system.

### Slide 25: References

[Speaker 3] These are the main works we build on: the five CNN architectures, the classic writer-identification work of Bulacu and Schomaker, and the tools we used — scikit-learn for the classifiers and Optuna for Bayesian tuning, with PyTorch for the feature extraction.

---

## All

### Slide 26: Thank you / questions

[All] Thank you for your attention. We are happy to take your questions — and if you like, we can run the live demo on any page you choose.
