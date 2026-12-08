"""
ResNet50 / EfficientNet-B0 features for the SAME 224 x 224 handwriting patches used with
AlexNet, VGG16 and MobileNetV2.

The patches are read from 2_patched/processed_patches/ in the order of
2_patched/features/alexnet_patch_index.csv (made by extract_alexnet_patches.py), so row i
of these features is the same patch as row i of every other CNN's features.

Neither network has an FC7-like hidden layer: their standard feature vector is the
global-average-pooled output just before the final classification layer (removed here).
  resnet50      -> 2,048-D  (ImageNet weights IMAGENET1K_V2)
  efficientnet  -> 1,280-D  (EfficientNet-B0, ImageNet weights IMAGENET1K_V1)

Outputs (2_patched/features/):
  <cnn>_patch_features.npy   (3,974 x D)
  <cnn>_patch_features.csv   Image_Name, Label, Page, Feature_1 ... Feature_D

  python 2_patched/code/extract_cnn_patches.py resnet50
  python 2_patched/code/extract_cnn_patches.py efficientnet
"""
import sys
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


def load_feature_extractor(cnn, device):
    """Pretrained CNN with its final classification layer removed -> global-pooled features."""
    if cnn == "resnet50":
        model = models.resnet50(weights="IMAGENET1K_V2"); model.fc = nn.Identity(); dim = 2048
    elif cnn == "efficientnet":
        model = models.efficientnet_b0(weights="IMAGENET1K_V1"); model.classifier = nn.Identity(); dim = 1280
    else:
        raise SystemExit(f"unknown CNN {cnn!r}: use resnet50 or efficientnet")
    return model.to(device).eval(), dim


if __name__ == "__main__":
    cnn = sys.argv[1] if len(sys.argv) > 1 else "resnet50"
    t0 = time.time()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    index = pd.read_csv(FEATURES_DIR / "alexnet_patch_index.csv")
    paths = [PATCH_DIR / f"{page}_p{k:02d}.png" for page, k in zip(index["Page"], index["Patch"])]
    missing = [p for p in paths if not p.exists()]
    assert not missing, f"{len(missing)} patch images missing, e.g. {missing[0]}"
    print(f"{cnn} | device: {device} | {len(paths)} patches from {index['Page'].nunique()} pages, "
          f"{index['Writer'].nunique()} writers")

    model, dim = load_feature_extractor(cnn, device)
    feats = []
    with torch.no_grad():
        for i in range(0, len(paths), BATCH):
            batch = torch.stack([to_tensor(Image.open(p).convert("RGB")) for p in paths[i:i + BATCH]])
            feats.append(model(batch.to(device)).cpu().numpy())
            if (i // BATCH) % 25 == 0:
                print(f"   {min(i + BATCH, len(paths))}/{len(paths)} patches", flush=True)
    X = np.concatenate(feats).astype(np.float32)
    assert X.shape == (len(paths), dim), X.shape

    np.save(FEATURES_DIR / f"{cnn}_patch_features.npy", X)
    meta = pd.DataFrame({"Image_Name": [f"{p}_p{k:02d}" for p, k in zip(index["Page"], index["Patch"])],
                         "Label": index["Writer"], "Page": index["Page"]})
    feat = pd.DataFrame(X, columns=[f"Feature_{i + 1}" for i in range(X.shape[1])])
    pd.concat([meta, feat], axis=1).to_csv(FEATURES_DIR / f"{cnn}_patch_features.csv", index=False)
    print(f"\n{cnn} (global-pooled {dim}-D) patch features: {X.shape} | {time.time() - t0:.0f}s")
    print(f"Saved {FEATURES_DIR / f'{cnn}_patch_features.npy'} and .csv")
