"""
VGG16 FC7 (no ReLU) features for the SAME 224 x 224 handwriting patches used with AlexNet.

The patches are read from 2_patched/processed_patches/ in the order of
2_patched/features/alexnet_patch_index.csv (made by extract_alexnet_patches.py), so row i
of the VGG16 features is the same patch as row i of the AlexNet features.

VGG16 classifier: [0] Linear 25088->4096 (FC6), [1] ReLU, [2] Dropout, [3] Linear 4096->4096 (FC7),
                  [4] ReLU, [5] Dropout, [6] Linear 4096->1000.  Kept: [0..3] -> FC7 before its ReLU.

Outputs (2_patched/features/):
  vgg16_patch_features.npy   (3,974 x 4096)
  vgg16_patch_features.csv   Image_Name, Label, Page, Feature_1 ... Feature_4096

  python 2_patched/code/extract_vgg16_patches.py
"""
import time
from pathlib import Path
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from PIL import Image
from torchvision import models, transforms

STAGE_DIR = Path(__file__).resolve().parent.parent       # 2_patched
FEATURES_DIR = STAGE_DIR / "features"
PATCH_DIR = STAGE_DIR / "processed_patches"
BATCH = 16

to_tensor = transforms.Compose([
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),   # ImageNet, as for AlexNet
])


def load_vgg16_feature_extractor(device):
    """Pretrained VGG16 (ImageNet) cut after FC7, before its ReLU -> 4096-D output."""
    model = models.vgg16(weights="IMAGENET1K_V1")
    model.classifier = nn.Sequential(*list(model.classifier.children())[:4])
    return model.to(device).eval()


if __name__ == "__main__":
    t0 = time.time()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    index = pd.read_csv(FEATURES_DIR / "alexnet_patch_index.csv")
    paths = [PATCH_DIR / f"{page}_p{k:02d}.png" for page, k in zip(index["Page"], index["Patch"])]
    missing = [p for p in paths if not p.exists()]
    assert not missing, f"{len(missing)} patch images missing, e.g. {missing[0]}"
    print(f"Device: {device} | {len(paths)} patches from {index['Page'].nunique()} pages, "
          f"{index['Writer'].nunique()} writers")

    model = load_vgg16_feature_extractor(device)
    feats = []
    with torch.no_grad():
        for i in range(0, len(paths), BATCH):
            batch = torch.stack([to_tensor(Image.open(p).convert("RGB")) for p in paths[i:i + BATCH]])
            feats.append(model(batch.to(device)).cpu().numpy())
            if (i // BATCH) % 25 == 0:
                print(f"   {min(i + BATCH, len(paths))}/{len(paths)} patches", flush=True)
    X = np.concatenate(feats).astype(np.float32)
    assert X.shape == (len(paths), 4096), X.shape

    np.save(FEATURES_DIR / "vgg16_patch_features.npy", X)
    meta = pd.DataFrame({"Image_Name": [f"{p}_p{k:02d}" for p, k in zip(index["Page"], index["Patch"])],
                         "Label": index["Writer"], "Page": index["Page"]})
    feat = pd.DataFrame(X, columns=[f"Feature_{i + 1}" for i in range(X.shape[1])])
    pd.concat([meta, feat], axis=1).to_csv(FEATURES_DIR / "vgg16_patch_features.csv", index=False)
    print(f"\nVGG16 FC7 (no ReLU) patch features: {X.shape} | {time.time() - t0:.0f}s")
    print(f"Saved {FEATURES_DIR / 'vgg16_patch_features.npy'} and .csv")
