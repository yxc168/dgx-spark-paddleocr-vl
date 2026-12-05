"""FastAPI wrapper around the PaddleOCR-VL-1.6 pipeline.

The VLM is served by vLLM on the GPU; PaddleOCR/PaddleX runs the layout model
(PP-DocLayoutV3) on the CPU and assembles Markdown.

Two endpoints:
  POST /v1/ocr          multipart image  -> {markdown, seconds, pages}
  POST /layout-parsing  PaddleX-style    -> {result: {layoutParsingResults: [...]}}
"""

import base64
import glob
import os
import tempfile
import threading
import time

from fastapi import FastAPI, File, UploadFile
from pydantic import BaseModel

from paddleocr import PaddleOCRVL

app = FastAPI(title="PaddleOCR-VL on DGX Spark")
_pipeline = None
_lock = threading.Lock()


def get_pipeline():
    global _pipeline
    if _pipeline is None:
        _pipeline = PaddleOCRVL(
            pipeline_version=os.getenv("PIPELINE_VERSION", "v1.6"),
            vl_rec_backend="vllm-server",
            vl_rec_server_url=os.getenv("VLLM_URL", "http://127.0.0.1:8010/v1"),
            # Must match vLLM's --served-model-name, not the internal 0.9B alias.
            vl_rec_api_model_name=os.getenv("VLLM_MODEL", "PaddleOCR-VL-1.6"),
            device=os.getenv("PADDLE_DEVICE", "cpu"),
            use_doc_orientation_classify=os.getenv("ORIENTATION", "false").lower() == "true",
            use_doc_unwarping=os.getenv("UNWARP", "false").lower() == "true",
            use_seal_recognition=os.getenv("SEAL", "true").lower() == "true",
        )
    return _pipeline


def run_file(path: str):
    t0 = time.time()
    with _lock:
        out = list(get_pipeline().predict(path))
    elapsed = time.time() - t0

    result = out[0]
    md_dir = tempfile.mkdtemp()
    result.save_to_markdown(save_path=md_dir)
    md_files = glob.glob(os.path.join(md_dir, "*.md"))
    markdown = open(md_files[0], encoding="utf-8").read() if md_files else ""
    return markdown, elapsed, len(out)


@app.get("/health")
def health():
    return {"status": "ok", "pipeline_ready": _pipeline is not None}


@app.post("/v1/ocr")
async def ocr(file: UploadFile = File(...)):
    data = await file.read()
    if not data:
        return {"error": "empty file"}
    suffix = os.path.splitext(file.filename or "page.png")[1] or ".png"
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "page" + suffix)
        with open(path, "wb") as fh:
            fh.write(data)
        markdown, elapsed, pages = run_file(path)
    return {"markdown": markdown, "seconds": round(elapsed, 2), "pages": pages}


class LayoutRequest(BaseModel):
    file: str
    fileType: int = 1
    visualize: bool = False


@app.post("/layout-parsing")
def layout_parsing(req: LayoutRequest):
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "page.png")
        with open(path, "wb") as fh:
            fh.write(base64.b64decode(req.file))
        markdown, elapsed, pages = run_file(path)
    return {
        "errorCode": 0,
        "errorMsg": "Success",
        "result": {"layoutParsingResults": [{"markdown": {"text": markdown}}]},
        "seconds": round(elapsed, 2),
        "pages": pages,
    }
