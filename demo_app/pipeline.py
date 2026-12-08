"""
Real processing of one uploaded page, stage by stage, for the demo.

Every stage calls the project's own code (2_patched/code/extract_alexnet_patches.py) and the saved model
(demo_app/model_store.py), and yields its real results as soon as that stage has finished:

  upload      validate the image (format, corrupted, size), page preview
  ink         handwriting mask: dark ink pixels (grey < INK_LEVEL) minus printed ruled lines
              (horizontal runs >= LINE_LEN), exactly ex.handwriting_mask
  grid        224x224 grid on the full-resolution page, 3% border skipped, ink share of every cell;
              the kept patches are exactly ex.page_patches (the 20 most handwritten, >= 1% ink)
  patches     the kept 224x224 crops
  preprocess  ex.to_tensor = ToTensor (0-255 -> 0-1, HWC -> CHW) + Normalize (ImageNet mean / std); no resizing
  model       frozen AlexNet up to FC7 (no ReLU, 4096 values) -> StandardScaler -> PCA 64 -> Logistic Regression
              -> 40 writer probabilities per patch
  page        page decision: mean probability over the page's patches (as in the result files), plus majority voting
"""
import base64
import hashlib
import io
import sys
import threading
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageOps

APP = Path(__file__).resolve().parent
PROJECT = APP.parent
sys.path.append(str(PROJECT / '2_patched' / 'code'))
import extract_alexnet_patches as ex          # noqa: E402  (the project's patch rules + AlexNet extractor)
from model_store import load_or_train         # noqa: E402
import verify_store as vs                     # noqa: E402

DISPLAY_H = 860                     # page preview height sent to the browser
MAX_BYTES = 30 * 1024 * 1024
FORMATS = {'JPEG', 'PNG'}
MIN_SIDE = ex.PATCH + 2 * 40        # smaller than this cannot hold a single 224x224 patch inside the border
MEAN = np.array([0.485, 0.456, 0.406]); STD = np.array([0.229, 0.224, 0.225])

DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
_lock = threading.Lock()
BUNDLE = load_or_train()
PIPE = BUNDLE['pipeline']
WRITERS = np.array(BUNDLE['writers'])
VER = vs.load_or_train()                               # writer-independent verifier (Compare tab)
CNN = ex.load_alexnet_feature_extractor(DEVICE)       # pre-trained AlexNet cut after FC7, before its ReLU

# dataset pages, so an uploaded copy of a dataset page can be recognised (and flagged as train / test)
DATASET = PROJECT / 'dataset' / 'done'
_TEST = set(BUNDLE['test_pages'])
KNOWN = {}
for f in sorted(DATASET.glob('*/*')):
    page_id = f"{f.parent.name}/{Path(f.name).stem}"
    KNOWN[hashlib.md5(f.read_bytes()).hexdigest()] = {
        'page': page_id, 'writer': f.parent.name, 'split': 'test' if page_id in _TEST else 'train'}


def b64(img, fmt='JPEG', quality=82):
    buf = io.BytesIO()
    img.save(buf, fmt, quality=quality) if fmt == 'JPEG' else img.save(buf, fmt)
    return f"data:image/{fmt.lower()};base64,{base64.b64encode(buf.getvalue()).decode()}"


class PageError(Exception):
    pass


def _front(name, raw, keep):
    """Stages shared by both tabs: upload, ink, grid, patches, preprocess. Fills `keep` for the later stages."""
    t_all = time.time()

    # ── upload ──
    t0 = time.time()
    if not raw:
        raise PageError('The file is empty.')
    if len(raw) > MAX_BYTES:
        raise PageError(f'The file is too large ({len(raw) / 1e6:.0f} MB; limit {MAX_BYTES // 1e6:.0f} MB).')
    try:
        img = Image.open(io.BytesIO(raw))
        fmt = img.format
        img.load()
    except Exception:
        raise PageError('This file is not a readable image (corrupted or not an image).')
    if fmt not in FORMATS:
        raise PageError(f'Unsupported format "{fmt}". Please upload JPG, JPEG or PNG.')
    img = ImageOps.exif_transpose(img).convert('RGB')        # phone photos: apply the camera's rotation flag
    W, H = img.size
    if min(W, H) < MIN_SIDE:
        raise PageError(f'The image is too small ({W}x{H}px). A page needs at least {MIN_SIDE}px on each side '
                        f'to hold a 224x224 patch.')
    s = DISPLAY_H / H
    disp = img.resize((round(W * s), DISPLAY_H), Image.LANCZOS)
    match = KNOWN.get(hashlib.md5(raw).hexdigest())
    yield 'upload', {'name': name, 'format': fmt, 'width': W, 'height': H, 'bytes': len(raw),
                     'display': b64(disp), 'dw': disp.width, 'dh': disp.height, 'scale': s,
                     'dataset': match, 'ms': round(1000 * (time.time() - t0))}

    # ── ink: the project's handwriting mask ──
    t0 = time.time()
    gray = np.asarray(img.convert('L'))
    ink = gray < ex.INK_LEVEL
    hand = ex.handwriting_mask(gray)                          # ink minus long horizontal runs (ruled lines)
    lines = ink & ~hand
    small = lambda m: np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize(disp.size, Image.BOX)) > 40
    hs, ls = small(hand), small(lines)
    over = np.asarray(disp).astype(np.float32) * 0.45 + np.array([251, 247, 240]) * 0.55   # faded page (parchment)
    over[ls] = (242, 112, 94)                                 # ruled lines (removed, coral)
    over[hs] = (15, 122, 101)                                 # handwriting (kept, emerald ink)
    yield 'ink', {'overlay': b64(Image.fromarray(over.astype(np.uint8))),
                  'ink_pct': float(ink.mean()), 'hand_pct': float(hand.mean()), 'lines_pct': float(lines.mean()),
                  'ink_level': ex.INK_LEVEL, 'line_len': ex.LINE_LEN, 'ms': round(1000 * (time.time() - t0))}
    if hand.mean() < 0.002:
        raise PageError('No handwriting found on this page (almost no dark ink after removing ruled lines).')

    # ── grid + selection: identical to ex.page_patches ──
    t0 = time.time()
    P_ = ex.PATCH
    m = int(ex.MARGIN * min(H, W))
    cells = []
    for top in range(m, H - P_ - m + 1, P_):
        for left in range(m, W - P_ - m + 1, P_):
            cells.append({'left': left, 'top': top, 'ink': float(hand[top:top + P_, left:left + P_].mean())})
    kept = ex.page_patches(img)                               # [(ink, left, top)] — the project's own selection
    rank = {(l, t): k for k, (_, l, t) in enumerate(kept)}
    for c in cells:
        k = rank.get((c['left'], c['top']))
        c['rank'] = k
        c['status'] = 'kept' if k is not None else ('blank' if c['ink'] < ex.MIN_INK else 'not top')
    yield 'grid', {'cells': cells, 'margin': m, 'patch': P_, 'kept': len(kept), 'max_patches': ex.MAX_PATCHES,
                   'min_ink': ex.MIN_INK, 'margin_pct': ex.MARGIN, 'ms': round(1000 * (time.time() - t0))}
    if not kept:
        raise PageError('No 224x224 square on this page has enough handwriting (>= 1% ink).')

    # ── patches ──
    t0 = time.time()
    crops = [img.crop((l, t, l + P_, t + P_)) for _, l, t in kept]
    yield 'patches', {'patches': [{'rank': k, 'left': l, 'top': t, 'ink': float(i), 'img': b64(c, quality=85)}
                                  for k, ((i, l, t), c) in enumerate(zip(kept, crops))],
                      'ms': round(1000 * (time.time() - t0))}

    # ── preprocessing: the project's to_tensor ──
    t0 = time.time()
    tensors = [ex.to_tensor(c) for c in crops]
    raw0 = np.asarray(crops[0]).astype(np.float32)            # H x W x 3, 0..255
    t01 = raw0 / 255.0
    tn = tensors[0].numpy()                                   # 3 x 224 x 224, normalised
    chan = []
    for c in range(3):
        a = tn[c]
        g = ((a - a.min()) / max(a.max() - a.min(), 1e-6) * 255).astype(np.uint8)
        chan.append(b64(Image.fromarray(g), 'PNG'))
    yield 'preprocess', {
        'shape_in': list(raw0.shape), 'shape_out': list(tn.shape),
        'range_in': [float(raw0.min()), float(raw0.max())], 'range_01': [float(t01.min()), float(t01.max())],
        'mean': MEAN.tolist(), 'std': STD.tolist(),
        'chan_mean_after': [float(tn[c].mean()) for c in range(3)],
        'chan_range_after': [[float(tn[c].min()), float(tn[c].max())] for c in range(3)],
        'channels': chan, 'n': len(tensors), 'ms': round(1000 * (time.time() - t0))}
    keep.update(img=img, crops=crops, tensors=tensors, match=match, t_all=t_all, md5=hashlib.md5(raw).hexdigest())


def _fc7(tensors):
    """Frozen, pre-trained AlexNet up to FC7 (no ReLU): 4,096 values per patch."""
    t0 = time.time()
    with _lock, torch.no_grad():
        fc7 = CNN(torch.stack(tensors).to(DEVICE)).cpu().numpy()
    return fc7, time.time() - t0


def process(name, raw):
    """IDENTIFY tab. Generator of (stage, data) for one page. Raises PageError with a readable message on failure."""
    keep = {}
    yield from _front(name, raw, keep)
    t_all = keep['t_all']

    # ── model: frozen AlexNet FC7 -> scaler -> PCA 64 -> logistic regression ──
    t0 = time.time()
    fc7, t_cnn = _fc7(keep['tensors'])
    Z = PIPE[:-1].transform(fc7)                               # StandardScaler + PCA (64)
    P = PIPE[-1].predict_proba(Z)                              # 40 writer probabilities per patch
    pred = P.argmax(1)
    groups64 = np.abs(fc7).reshape(len(fc7), 64, 64).mean(2)   # 4,096 FC7 values shown as 64 groups
    yield 'model', {
        'device': str(DEVICE), 'fc7_dim': int(fc7.shape[1]), 'pca_dim': int(Z.shape[1]),
        'cnn_ms': round(1000 * t_cnn), 'ms': round(1000 * (time.time() - t0)),
        'patches': [{'pred': WRITERS[pred[i]], 'conf': float(P[i].max()),
                     'probs': [round(float(v), 5) for v in P[i]],
                     'fc7': [round(float(v), 3) for v in groups64[i]],
                     'fc7_stats': [float(fc7[i].min()), float(fc7[i].max()), float((fc7[i] < 0).mean())],
                     'pca': [round(float(v), 3) for v in Z[i]]} for i in range(len(P))]}

    # ── page decision ──
    avg = P.mean(0)
    votes = np.bincount(pred, minlength=len(WRITERS))
    top_votes = np.flatnonzero(votes == votes.max())
    order = np.argsort(avg)[::-1]
    yield 'page', {
        'avg': [round(float(v), 5) for v in avg], 'votes': votes.tolist(),
        'winner': WRITERS[order[0]], 'confidence': float(avg[order[0]]),
        'runner_up': WRITERS[order[1]], 'margin': float(avg[order[0]] - avg[order[1]]),
        'vote_winner': None if len(top_votes) > 1 else WRITERS[top_votes[0]],
        'vote_tie': [WRITERS[i] for i in top_votes] if len(top_votes) > 1 else [],
        'agree': int((pred == order[0]).sum()), 'n': int(len(P)),
        'total_ms': round(1000 * (time.time() - t_all))}


def verify_page(name, raw):
    """COMPARE tab, one page: shared stages, then its handwriting fingerprint. Returns the data compare() needs."""
    keep = {}
    yield from _front(name, raw, keep)
    t0 = time.time()
    fc7, t_cnn = _fc7(keep['tensors'])
    U = vs.embed(VER, fc7)                                     # unit-length patch fingerprints (LDA space)
    fp = vs.unit(U.mean(0))                                    # page fingerprint
    keep.update(U=U, fp=fp)
    yield 'embed', {'n': len(U), 'dims': int(U.shape[1]), 'fc7_dim': int(fc7.shape[1]), 'pca_dim': VER['n_pca'],
                    'consistency': float((U @ fp).mean()), 'fp': [round(float(v), 4) for v in fp],
                    'device': str(DEVICE), 'cnn_ms': round(1000 * t_cnn), 'ms': round(1000 * (time.time() - t0)),
                    'total_ms': round(1000 * (time.time() - keep['t_all']))}
    return keep


def compare(a, b):
    """Same writer? Cosine similarity of the two page fingerprints against the verifier's threshold."""
    sim, thr = float(a['fp'] @ b['fp']), float(VER['threshold'])
    S = a['U'] @ b['U'].T                                      # every patch of A against every patch of B
    within = lambda U: float((U @ U.T)[~np.eye(len(U), dtype=bool)].mean()) if len(U) > 1 else 1.0
    pts = np.vstack([a['U'], b['U'], a['fp'], b['fp']])        # 2-D map: PCA of all fingerprints of this pair
    c = pts - pts.mean(0)
    _, _, vt = np.linalg.svd(c, full_matrices=False)
    xy = c @ vt[:2].T
    xy /= max(np.abs(xy).max(), 1e-9)
    na, nb = len(a['U']), len(b['U'])
    ma, mb = a['match'], b['match']
    train = set(VER['train_writers'])
    truth = None
    if ma and mb:
        truth = {'writer_a': ma['writer'], 'writer_b': mb['writer'], 'same': ma['writer'] == mb['writer'],
                 'seen_a': ma['writer'] in train, 'seen_b': mb['writer'] in train}
    m = VER['metrics']
    return {'similarity': sim, 'threshold': thr, 'same': sim >= thr, 'margin': sim - thr,
            'matrix': np.round(S, 3).tolist(), 'mean_cross': float(S.mean()),
            'within_a': within(a['U']), 'within_b': within(b['U']),
            'xy_a': np.round(xy[:na], 4).tolist(), 'xy_b': np.round(xy[na:na + nb], 4).tolist(),
            'fp_a': np.round(xy[-2], 4).tolist(), 'fp_b': np.round(xy[-1], 4).tolist(),
            'identical': a['md5'] == b['md5'], 'truth': truth,
            'hist': {'bins': m['hist_bins'], 'genuine': m['hist_genuine'], 'impostor': m['hist_impostor']}}


def info():
    m, vm = BUNDLE['metrics'], VER['metrics']
    return {'writers': WRITERS.tolist(), 'settings': BUNDLE['settings'], 'metrics': m, 'device': str(DEVICE),
            'rules': {'patch': ex.PATCH, 'max_patches': ex.MAX_PATCHES, 'min_ink': ex.MIN_INK,
                      'margin': ex.MARGIN, 'ink_level': ex.INK_LEVEL, 'line_len': ex.LINE_LEN},
            'test_pages': BUNDLE['test_pages'],
            'verify': {'threshold': VER['threshold'], 'n_pca': VER['n_pca'], 'shrinkage': VER['shrinkage'],
                       'holdout_writers': VER['holdout_writers'], 'holdout_pages': VER['holdout_pages'],
                       'train_writers': len(VER['train_writers']),
                       'metrics': {k: vm[k] for k in ('auc', 'eer', 'far', 'frr', 'balanced_accuracy',
                                                      'genuine_pairs', 'impostor_pairs', 'cv_eer')}}}


def sample_file(page_id):
    """Path of a dataset page (only pages known to the dataset; no free paths)."""
    for meta in KNOWN.values():
        if meta['page'] == page_id:
            writer, stem = page_id.split('/', 1)
            return next(f for f in (DATASET / writer).glob('*') if Path(f.name).stem == stem)
    return None
