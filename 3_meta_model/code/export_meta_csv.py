"""
Meta-model inputs as CSV: 3_meta_model/<data>/features/meta_features_<data>.csv
One row per (classifier, variant, page): Set = meta_train (Training 2 + Testing 1) or meta_test (Testing 2),
then the base model's 40 class probabilities P_<writer> (the features the meta model learns from).

  python 3_meta_model/code/export_meta_csv.py normal patched
"""
import re
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def export(data):
    npz_path = ROOT / data / "features" / f"meta_features_{data}.npz"
    z = np.load(npz_path, allow_pickle=True)
    writers, names = z["writers"], z["page_names"]
    train_pages = np.concatenate([np.sort(z["pages_training2"]), np.sort(z["pages_testing1"])])
    test_pages = np.sort(z["pages_testing2"])
    keys = sorted({k.rsplit("__", 1)[0] for k in z.files if "__" in k})
    frames = []
    for k in keys:
        clf, variant = k.split("__")
        for split, pages, Xk, yk in (("meta_train", train_pages, "meta_train_X", "meta_train_y"),
                                     ("meta_test", test_pages, "meta_test_X", "meta_test_y")):
            Xm, ym = z[f"{k}__{Xk}"], z[f"{k}__{yk}"]
            assert len(Xm) == len(pages), f"{k} {split}: {len(Xm)} rows vs {len(pages)} pages"
            df = pd.DataFrame(Xm, columns=[f"P_{w}" for w in writers])
            df.insert(0, "Writer", writers[ym])
            df.insert(0, "Page", names[pages])
            df.insert(0, "Set", split)
            df.insert(0, "Variant", variant)
            df.insert(0, "Classifier", re.sub("_", " ", clf))
            frames.append(df)
    out = ROOT / data / "features" / f"meta_features_{data}.csv"
    pd.concat(frames, ignore_index=True).to_csv(out, index=False, float_format="%.6f")
    print(f"Saved {out} ({sum(len(f) for f in frames)} rows)")


if __name__ == "__main__":
    for d in sys.argv[1:] or ["normal", "patched"]:
        export(d)
