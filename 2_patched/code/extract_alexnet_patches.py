"""
Patch-based AlexNet FC7 (no ReLU) features for writer identification.

Each full-resolution page is cut into non-overlapping 224 x 224 patches, so AlexNet
sees the handwriting at its real stroke size (no shrinking). Patches are ranked by
handwriting ink (ruled lines removed) and the MAX_PATCHES richest are kept per page.

200 pages x ~20 patches -> ~4000 samples instead of 200.
Every patch keeps its page id, so train/test can be split BY PAGE (no leakage).

Outputs (2_patched/features/):
  alexnet_patch_features.npy   (n_patches, 4096)
  alexnet_patch_labels.npy     writer label per patch
  alexnet_patch_groups.npy     page id per patch, e.g. "A/page_1"
  alexnet_patch_index.csv      page, patch number, position, ink ratio
Patches as AlexNet sees them: 2_patched/processed_patches/<writer>/<page>_pNN.png
"""
import os
import sys
import numpy as np
import pandas as pd
import torch
from pathlib import Path
from PIL import Image
from scipy.ndimage import binary_opening
from torchvision import transforms

import torch.nn as nn
from torchvision import models

STAGE_DIR = Path(__file__).resolve().parent.parent       # 2_patched
PROJECT_DIR = STAGE_DIR.parent                            # handwriting_biometric
DATASET_PATH = PROJECT_DIR / "dataset" / "done"
FEATURES_DIR = STAGE_DIR / "features"
PATCH_DIR = STAGE_DIR / "processed_patches"
VALID_EXTENSIONS = {".jpg", ".jpeg", ".png"}


def collect_image_paths(dataset_path):
    """[(image_path, writer)] for every page under dataset/done/<writer>/."""
    image_data = []
    for dirpath, _, filenames in os.walk(dataset_path):
        for filename in filenames:
            file_path = Path(dirpath) / filename
            if file_path.suffix.lower() in VALID_EXTENSIONS:
                image_data.append((str(file_path), file_path.parent.name))
    image_data.sort(key=lambda x: (x[1], x[0]))
    return image_data


def load_alexnet_feature_extractor(device):
    """Pretrained AlexNet (ImageNet) cut after FC7, before its ReLU -> 4096-D output."""
    model = models.alexnet(weights="IMAGENET1K_V1")
    model.classifier = nn.Sequential(*list(model.classifier.children())[:5])
    return model.to(device).eval()

PATCH = 224          # AlexNet input size
MAX_PATCHES = 20     # richest patches kept per page
MIN_INK = 0.01       # minimum handwriting-ink fraction for a patch to count
INK_LEVEL = 150      # grey level below which a pixel is ink
MARGIN = 0.03        # skip this fraction of the page border (scan shadows/edges)
LINE_LEN = 61        # a horizontal run this long is a ruled line, not handwriting

to_tensor = transforms.Compose([
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])


def handwriting_mask(gray):
    """Dark pixels minus long horizontal runs (the printed ruled lines)."""
    ink = gray < INK_LEVEL
    lines = binary_opening(ink, structure=np.ones((1, LINE_LEN), bool))
    return ink & ~lines


def page_patches(img):
    """Return [(ink, left, top)] for the MAX_PATCHES most handwritten patches."""
    mask = handwriting_mask(np.asarray(img.convert("L")))
    H, W = mask.shape
    m = int(MARGIN * min(H, W))
    cands = []
    for top in range(m, H - PATCH - m + 1, PATCH):
        for left in range(m, W - PATCH - m + 1, PATCH):
            ink = mask[top:top + PATCH, left:left + PATCH].mean()
            if ink >= MIN_INK:
                cands.append((ink, left, top))
    cands.sort(reverse=True)
    return cands[:MAX_PATCHES]


if __name__ == "__main__":
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Device: {device}")
    image_data = collect_image_paths(DATASET_PATH)
    print(f"Found {len(image_data)} pages, {len(set(l for _, l in image_data))} writers")

    model = load_alexnet_feature_extractor(device)
    feats, labels, groups, index = [], [], [], []

    with torch.no_grad():
        for i, (path, label) in enumerate(image_data):
            img = Image.open(path).convert("RGB")
            page = f"{label}/{Path(path).stem}"
            out_dir = PATCH_DIR / label
            out_dir.mkdir(parents=True, exist_ok=True)

            crops = []
            for k, (ink, left, top) in enumerate(page_patches(img)):
                crop = img.crop((left, top, left + PATCH, top + PATCH))
                crop.save(out_dir / f"{Path(path).stem}_p{k:02d}.png")
                crops.append(to_tensor(crop))
                index.append({"Page": page, "Writer": label, "Patch": k,
                              "Left": left, "Top": top, "Ink Ratio": round(ink, 4)})
            if not crops:
                print(f"   [WARN] no handwriting patches on {page}")
                continue

            out = model(torch.stack(crops).to(device)).cpu().numpy()
            feats.append(out)
            labels += [label] * len(out)
            groups += [page] * len(out)
            if (i + 1) % 20 == 0 or i + 1 == len(image_data):
                print(f"   Processed {i + 1}/{len(image_data)} pages, {sum(len(f) for f in feats)} patches")

    X = np.concatenate(feats)
    np.save(FEATURES_DIR / "alexnet_patch_features.npy", X)
    np.save(FEATURES_DIR / "alexnet_patch_labels.npy", np.array(labels))
    np.save(FEATURES_DIR / "alexnet_patch_groups.npy", np.array(groups))
    idx = pd.DataFrame(index)
    idx.to_csv(FEATURES_DIR / "alexnet_patch_index.csv", index=False)

    per_page = idx.groupby("Page").size()
    print(f"\nPatch features: {X.shape} | patches/page min {per_page.min()}, "
          f"mean {per_page.mean():.1f}, max {per_page.max()}")
    print(f"Saved {FEATURES_DIR}/alexnet_patch_*.npy and patches in {PATCH_DIR}")
