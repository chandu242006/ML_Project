"""
MobileNetV2 features for the SAME 224 x 224 handwriting patches used with AlexNet and VGG16.

The patches are read from 2_patched/processed_patches/ in the order of
2_patched/features/alexnet_patch_index.csv (made by extract_alexnet_patches.py), so row i
of these features is the same patch as row i of the AlexNet / VGG16 features.

MobileNetV2 has no FC7-like hidden layer: features -> global average pool (1,280) -> classifier
(Dropout + Linear 1280->1000). Kept: the 1,280-D global-pooled vector (classifier removed),
the standard MobileNetV2 feature vector.

Outputs (2_patched/features/):
  mobilenet_patch_features.npy   (3,974 x 1280)
  mobilenet_patch_features.csv   Image_Name, Label, Page, Feature_1 ... Feature_1280

  python 2_patched/code/extract_mobilenet_patches.py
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
BATCH = 32

to_tensor = transforms.Compose([
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),   # ImageNet, as for AlexNet
])


def load_mobilenet_feature_extractor(device):
    """Pretrained MobileNetV2 (ImageNet), classifier removed -> 1280-D global-pooled features."""
    model = models.mobilenet_v2(weights="IMAGENET1K_V1")
    model.classifier = nn.Identity()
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

    model = load_mobilenet_feature_extractor(device)
    feats = []
    with torch.no_grad():
        for i in range(0, len(paths), BATCH):
            batch = torch.stack([to_tensor(Image.open(p).convert("RGB")) for p in paths[i:i + BATCH]])
            feats.append(model(batch.to(device)).cpu().numpy())
            if (i // BATCH) % 25 == 0:
                print(f"   {min(i + BATCH, len(paths))}/{len(paths)} patches", flush=True)
    X = np.concatenate(feats).astype(np.float32)
    assert X.shape == (len(paths), 1280), X.shape

    np.save(FEATURES_DIR / "mobilenet_patch_features.npy", X)
    meta = pd.DataFrame({"Image_Name": [f"{p}_p{k:02d}" for p, k in zip(index["Page"], index["Patch"])],
                         "Label": index["Writer"], "Page": index["Page"]})
    feat = pd.DataFrame(X, columns=[f"Feature_{i + 1}" for i in range(X.shape[1])])
    pd.concat([meta, feat], axis=1).to_csv(FEATURES_DIR / "mobilenet_patch_features.csv", index=False)
    print(f"\nMobileNetV2 (global-pooled 1280-D) patch features: {X.shape} | {time.time() - t0:.0f}s")
    print(f"Saved {FEATURES_DIR / 'mobilenet_patch_features.npy'} and .csv")
