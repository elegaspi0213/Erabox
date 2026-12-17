"""Gets the two face models People uses into models/ (bundled into Erabox.exe).

Both come from the OpenCV Zoo (https://github.com/opencv/opencv_zoo) and are checked against
the SHA-256 that the zoo's Git LFS pointers publish, so a changed or broken file is refused.
SFace (38 MB) then gets 8-bit weights (onnxruntime dynamic quantization, 10 MB) to keep the
installer small; its faceprints stay ~0.99 cosine to the original's.

  pip install onnx onnxruntime
  python tools/get_face_models.py [models_dir] [download_cache_dir]
"""
import hashlib
import shutil
import sys
import urllib.request
from pathlib import Path

ZOO = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/"
MODELS = {
    "face_detection_yunet_2023mar.onnx": (
        "face_detection_yunet/face_detection_yunet_2023mar.onnx",
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"),
    "face_recognition_sface_2021dec.onnx": (
        "face_recognition_sface/face_recognition_sface_2021dec.onnx",
        "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79"),
}
NOTICE = """Face models used by Erabox's People view (run on your PC only)

face_detection_yunet_2023mar.onnx  YuNet by Shiqi Yu et al., MIT License
  https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet
  MIT License

  Copyright (c) 2020 Shiqi Yu <shiqi.yu@gmail.com>

  Permission is hereby granted, free of charge, to any person obtaining a copy
  of this software and associated documentation files (the "Software"), to deal
  in the Software without restriction, including without limitation the rights
  to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
  copies of the Software, and to permit persons to whom the Software is
  furnished to do so, subject to the following conditions:

  The above copyright notice and this permission notice shall be included in all
  copies or substantial portions of the Software.

  THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
  IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
  FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
  AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
  LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
  OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
  SOFTWARE.

face_recognition_sface_2021dec_q8.onnx  SFace by Yaoyao Zhong et al., Apache License 2.0
  https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface
  Modified by Erabox: weights converted to 8-bit (onnxruntime dynamic quantization).
  Licensed under the Apache License, Version 2.0: https://www.apache.org/licenses/LICENSE-2.0
"""


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def quantize(src: Path, dest: Path):
    import onnx
    from onnxruntime.quantization import QuantType, quantize_dynamic

    m = onnx.load(str(src))
    # SFace lists its weights as graph inputs too, which stops the quantizer treating them as constants.
    names = {i.name for i in m.graph.initializer}
    keep = [i for i in m.graph.input if i.name not in names]
    del m.graph.input[:]
    m.graph.input.extend(keep)
    clean = dest.with_suffix(".clean.onnx")
    onnx.save(m, str(clean))
    quantize_dynamic(str(clean), str(dest), weight_type=QuantType.QInt8)
    clean.unlink()


def main():
    root = Path(__file__).resolve().parent.parent
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "models"
    cache = Path(sys.argv[2]) if len(sys.argv) > 2 else root / "face-models-src"
    out.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    for name, (rel, digest) in MODELS.items():
        dest = cache / name
        if dest.is_file() and sha256(dest) == digest:
            print(f"{name}: already here")
            continue
        tmp = dest.with_suffix(".part")
        print(f"{name}: downloading")
        with urllib.request.urlopen(ZOO + rel, timeout=120) as r, open(tmp, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        got = sha256(tmp)
        if got != digest:
            tmp.unlink()
            sys.exit(f"{name}: SHA-256 mismatch ({got}), refusing it")
        tmp.replace(dest)
    shutil.copyfile(cache / "face_detection_yunet_2023mar.onnx", out / "face_detection_yunet_2023mar.onnx")
    q8 = out / "face_recognition_sface_2021dec_q8.onnx"
    if not q8.is_file():
        quantize(cache / "face_recognition_sface_2021dec.onnx", q8)
    (out / "MODELS-LICENSE.txt").write_text(NOTICE, encoding="utf-8")
    print("Face models ready in", out)


if __name__ == "__main__":
    main()
