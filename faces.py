"""On-device face detection and recognition for the People view.

Everything runs locally with ONNX Runtime; no photo or face ever leaves the PC.

Models (bundled in models/, fetched by tools/get_face_models.py, checked by SHA-256):
  * YuNet (face_detection_yunet_2023mar.onnx, MIT, Shiqi Yu / OpenCV Zoo):
    finds faces and 5 landmarks (eyes, nose, mouth corners) in a 640x640 input.
  * SFace (face_recognition_sface_2021dec, Apache-2.0, OpenCV Zoo; shipped with 8-bit
    weights as ..._q8.onnx): turns an aligned 112x112 face into a 128-number "faceprint";
    two faces of the same person have a high cosine similarity.

The pre and post processing mirror OpenCV's FaceDetectorYN / FaceRecognizerSF, so the
results match what OpenCV gives (tested against it), without bundling OpenCV itself.
"""
import os
import sys
import threading
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

DET_SIZE = 640          # YuNet input (the 2023mar model has a fixed 640x640 input)
SCORE_MIN = 0.80        # detector confidence to keep a face
NMS_IOU = 0.3
WORK_MAX = 1600         # longest side the photo is decoded at for alignment

# Where SFace expects the eyes, nose and mouth corners in its 112x112 input.
_SFACE_DST = np.array([[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366],
                       [41.5493, 92.3655], [70.7299, 92.2041]], dtype=np.float64)

MODEL_FILES = {
    "det": "face_detection_yunet_2023mar.onnx",
    "rec": "face_recognition_sface_2021dec_q8.onnx",
}
REC_FALLBACK = "face_recognition_sface_2021dec.onnx"  # the zoo's original, if that's what's there


def _rec_file(d: Path) -> Path:
    p = d / MODEL_FILES["rec"]
    return p if p.is_file() else d / REC_FALLBACK


def models_dir() -> Path:
    env = os.environ.get("ERABOX_FACE_MODELS")
    if env:
        return Path(env)
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / "models"


def available() -> bool:
    d = models_dir()
    try:
        import onnxruntime  # noqa: F401
    except Exception:
        return False
    return (d / MODEL_FILES["det"]).is_file() and _rec_file(d).is_file()


def load_image(path, max_side=WORK_MAX):
    """Opens a photo upright as RGB, decoded no bigger than needed."""
    with Image.open(path) as im:
        if im.format == "JPEG":
            im.draft("RGB", (max_side, max_side))
        im = ImageOps.exif_transpose(im)
        if im.mode != "RGB":
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
                bg = Image.new("RGB", im.size, (255, 255, 255))
                bg.paste(im, mask=im.split()[-1])
                im = bg
            else:
                im = im.convert("RGB")
        s = min(1.0, max_side / max(im.size))
        if s < 1:
            im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.BILINEAR)
        else:
            im.load()
        return im


def _nms(boxes, scores, iou):
    x1, y1 = boxes[:, 0], boxes[:, 1]
    x2, y2 = x1 + boxes[:, 2], y1 + boxes[:, 3]
    areas = np.maximum(0, boxes[:, 2]) * np.maximum(0, boxes[:, 3])
    order = scores.argsort()[::-1]
    keep = []
    while order.size:
        i = order[0]
        keep.append(i)
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        inter = np.maximum(0, xx2 - xx1) * np.maximum(0, yy2 - yy1)
        o = inter / (areas[i] + areas[order[1:]] - inter + 1e-9)
        order = order[1:][o <= iou]
    return keep


def _similarity(src, dst):
    """Umeyama: the rotation + uniform scale + shift that best maps src points onto dst."""
    n = src.shape[0]
    mu_s, mu_d = src.mean(0), dst.mean(0)
    s0, d0 = src - mu_s, dst - mu_d
    var_s = (s0 ** 2).sum() / n
    cov = d0.T @ s0 / n
    U, S, Vt = np.linalg.svd(cov)
    D = np.eye(2)
    if np.linalg.det(cov) < 0:
        D[1, 1] = -1
    R = U @ D @ Vt
    scale = (S * np.diag(D)).sum() / var_s
    t = mu_d - scale * R @ mu_s
    M = np.zeros((2, 3))
    M[:, :2] = scale * R
    M[:, 2] = t
    return M


class FaceEngine:
    def __init__(self, model_dir=None, threads=2):
        import onnxruntime as ort
        d = Path(model_dir) if model_dir else models_dir()
        so = ort.SessionOptions()
        so.log_severity_level = 3
        so.intra_op_num_threads = threads
        so.inter_op_num_threads = 1
        prov = ["CPUExecutionProvider"]
        self.det = ort.InferenceSession(str(d / MODEL_FILES["det"]), so, providers=prov)
        self.rec = ort.InferenceSession(str(_rec_file(d)), so, providers=prov)
        self.lock = threading.Lock()
        self._det_out = [o.name for o in self.det.get_outputs()]

    # ------------------------------------------------------------ detection
    def detect(self, im: Image.Image):
        """Faces in an RGB PIL image: list of (x, y, w, h, score, landmarks[5x2]) in image px."""
        W, H = im.size
        s = min(DET_SIZE / W, DET_SIZE / H)
        rw, rh = max(1, round(W * s)), max(1, round(H * s))
        small = im.resize((rw, rh), Image.BILINEAR) if (rw, rh) != (W, H) else im
        canvas = np.zeros((DET_SIZE, DET_SIZE, 3), np.float32)
        canvas[:rh, :rw] = np.asarray(small, np.float32)[:, :, ::-1]  # RGB -> BGR, as OpenCV
        blob = canvas.transpose(2, 0, 1)[None]
        with self.lock:
            outs = dict(zip(self._det_out, self.det.run(self._det_out, {"input": blob})))
        boxes, scores, kps = [], [], []
        for stride in (8, 16, 32):
            cols = DET_SIZE // stride
            cls = np.clip(outs[f"cls_{stride}"][0, :, 0], 0, 1)
            obj = np.clip(outs[f"obj_{stride}"][0, :, 0], 0, 1)
            sc = np.sqrt(cls * obj)
            idx = np.nonzero(sc >= SCORE_MIN)[0]
            if not idx.size:
                continue
            r, c = (idx // cols).astype(np.float32), (idx % cols).astype(np.float32)
            bb = outs[f"bbox_{stride}"][0, idx]
            cx, cy = (c + bb[:, 0]) * stride, (r + bb[:, 1]) * stride
            w, h = np.exp(bb[:, 2]) * stride, np.exp(bb[:, 3]) * stride
            boxes.append(np.stack([cx - w / 2, cy - h / 2, w, h], 1))
            k = outs[f"kps_{stride}"][0, idx].reshape(-1, 5, 2)
            k = np.stack([(k[:, :, 0] + c[:, None]) * stride, (k[:, :, 1] + r[:, None]) * stride], 2)
            kps.append(k)
            scores.append(sc[idx])
        if not boxes:
            return []
        boxes, scores, kps = np.concatenate(boxes), np.concatenate(scores), np.concatenate(kps)
        keep = _nms(boxes, scores, NMS_IOU)
        res = []
        for i in keep:
            b = boxes[i] / s
            res.append((float(b[0]), float(b[1]), float(b[2]), float(b[3]), float(scores[i]), kps[i] / s))
        return res

    # ---------------------------------------------------------- recognition
    def align(self, im: Image.Image, landmarks):
        M = _similarity(np.asarray(landmarks, np.float64), _SFACE_DST)
        A = np.vstack([M, [0, 0, 1]])
        inv = np.linalg.inv(A)[:2].ravel()
        return im.transform((112, 112), Image.AFFINE, tuple(inv), resample=Image.BILINEAR)

    def embed(self, face112: Image.Image):
        x = np.asarray(face112, np.float32).transpose(2, 0, 1)[None]  # RGB, 0..255
        with self.lock:
            v = self.rec.run(None, {"data": x})[0][0].astype(np.float32)
        n = np.linalg.norm(v)
        return v / n if n else v

    def analyze(self, path):
        """(image size, [face dicts]) for one photo file."""
        return self.analyze_image(load_image(path))

    def analyze_image(self, im: Image.Image):
        """(image size, [face dicts]) for an upright RGB image no bigger than WORK_MAX."""
        out = []
        for x, y, w, h, score, lm in self.detect(im):
            out.append(dict(x=x, y=y, w=w, h=h, score=score,
                            emb=self.embed(self.align(im, lm))))
        return im.size, out


def face_crop(path, box, size=160):
    """A square portrait around a face (box = x, y, w, h as fractions of the upright photo)."""
    im = load_image(path, max_side=2400)
    W, H = im.size
    x, y, w, h = box[0] * W, box[1] * H, box[2] * W, box[3] * H
    side = min(max(w, h) * 1.7, W, H)
    cx, cy = x + w / 2, y + h / 2 - h * 0.05
    l = min(max(cx - side / 2, 0), W - side)  # slide the square inside the photo
    t = min(max(cy - side / 2, 0), H - side)
    crop = im.crop((round(l), round(t), round(l + side), round(t + side)))
    return crop.resize((size, size), Image.LANCZOS)
