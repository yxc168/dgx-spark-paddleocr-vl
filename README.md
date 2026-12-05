# PaddleOCR-VL 1.6 on DGX Spark (GB10 / arm64)

Run **PaddleOCR-VL-1.6** document parsing on an NVIDIA DGX Spark with **vLLM on the GPU** and the **PaddleOCR layout pipeline on the CPU**, packaged as a two-service Docker Compose stack.

Measured on a DGX Spark (GB10, 119.7 GiB unified memory): **4.7–4.9 s/page warm** on a 2.3 MB newspaper scan (3.95–4.32 s on an otherwise idle box), with the VLM taking ~1.7 GiB of weights and the whole stack reserving ~24 GB of unified memory at `--gpu-memory-utilization 0.20`. It coexists with a 27B–35B LLM running on the same box.

```
                 ┌──────────────────────────────┐
  image  ──────► │ api :8011 (CPU)              │
                 │ PaddleOCR 3.7 + PaddleX 3.7  │
                 │ PP-DocLayoutV3 (layout, CPU) │
                 └──────────────┬───────────────┘
                                │ OpenAI-style /v1
                 ┌──────────────▼───────────────┐
                 │ vllm :8010 (GPU, arm64)      │
                 │ PaddleOCR-VL-1.6-0.9B        │
                 └──────────────────────────────┘
```

## Why this exists

PaddleOCR-VL's official serving path expects a **PaddlePaddle GPU** build. There is no official `paddlepaddle-gpu` wheel for aarch64 + CUDA 13 + Blackwell (sm_121), so the usual `paddleocr genai_server --backend vllm` recipe does not install cleanly on a Spark.

This repo takes the pragmatic split that does work today:

- **VLM on GPU via vLLM** — vLLM has native `PaddleOCRVLForConditionalGeneration` support and publishes **multi-arch (amd64/arm64)** images.
- **Layout on CPU via PaddleOCR/PaddleX** — `PP-DocLayoutV3` is small (~131 MB) and runs fine on the Spark's 20-core CPU; no source-built wheel required.
- **Markdown assembled by PaddleX** — tables, reading order, headings, seals (optional).

No Paddle source build. No custom wheel. No `paddlepaddle-gpu`.

## Requirements

- NVIDIA DGX Spark (GB10), or another aarch64 + Blackwell machine with CUDA 13
- Driver 580.x+, Docker with NVIDIA Container Toolkit (`--gpus all` works)
- ~30 GB free disk (1.8 GB model + 1.5 GB image + caches)
- ~24 GB free unified memory for the default `GPU_MEM_UTIL=0.20`

## Quick start

```bash
git clone https://github.com/yxc168/dgx-spark-paddleocr-vl.git
cd dgx-spark-paddleocr-vl

# 1) Download PaddleOCR-VL-1.6 (1.8 GB). Uses hf-mirror by default.
./scripts/download_model.sh

# 2) Build the CPU pipeline image and start both services
docker compose up -d --build

# 3) Wait for model load (~1-2 min), then check
curl -s localhost:8011/health
```

Transcribe a page:

```bash
curl -s -X POST http://localhost:8011/v1/ocr \
  -F file=@page.png | python3 -m json.tool | head
```

The response contains `markdown`, `seconds`, and `pages`.

PaddleX-compatible endpoint (base64 JSON):

```bash
python3 - <<'PY' > /tmp/req.json
import base64, json, pathlib
print(json.dumps({"file": base64.b64encode(pathlib.Path("page.png").read_bytes()).decode(),
                  "fileType": 1, "visualize": False}))
PY
curl -s -X POST http://localhost:8011/layout-parsing \
  -H 'Content-Type: application/json' --data-binary @/tmp/req.json
```

## Measured results

DGX Spark GB10, 119.7 GiB unified memory, driver 580.178.04, CUDA 13.0, 2026-12-05.
Page: PaddleOCR's `paddleocr_vl_demo.png` (2.3 MB newspaper scan). One page, sequential requests.

| Metric | Value |
|---|---|
| Model weights | 1.8 GB (`model.safetensors`) |
| vLLM model load | 1.7 GiB / 4.0 s |
| Cold request via Compose (pipeline init + first page) | 12.0 s |
| Warm request via Compose | **4.7–4.9 s** |
| Warm request, manual pipeline, idle box | 3.95–4.32 s |
| vLLM container memory | 4.7 GiB |
| API container memory | 0.9 GiB |
| vLLM unified reservation @ 0.20 | ~24 GB |
| Layout model | PP-DocLayoutV3, 131 MB, CPU |
| Pipeline image | 1.54 GB |

These are single-page numbers, not a throughput benchmark. With `--max-num-seqs` raised and multiple pages in flight, throughput scales; the 16-in-flight reference in [MindrLabs' CJK benchmark](https://github.com/MindrLabs/document-ocr-cjk-tables) reports 4.04 s/page on the same hardware.

## API

| Method | Path | Description |
|---|---|---|
| GET | `/health` | `{"status":"ok","pipeline_ready":bool}` |
| POST | `/v1/ocr` | multipart `file`; returns `{markdown, seconds, pages}` |
| POST | `/layout-parsing` | PaddleX-style `{file: base64, fileType: 1}`; returns `result.layoutParsingResults[0].markdown.text` |

## Configuration

`.env` (copy from `.env.example`):

| Variable | Default | Notes |
|---|---|---|
| `VLLM_IMAGE` | `vllm/vllm-openai:latest` | Must be a vLLM with `PaddleOCRVLForConditionalGeneration`; multi-arch images are published for amd64/arm64 |
| `GPU_MEM_UTIL` | `0.20` | Fraction of 119.7 GiB reserved by vLLM. Lower to `0.15` if another LLM owns the box |
| `MODELS_DIR` | `./models` | Contains `PaddleOCR-VL-1.6/` |
| `PADDLEX_CACHE` | `./paddlex-cache` | Persists PP-DocLayoutV3 and friends |
| `MODEL_SOURCE` | `modelscope` | PaddleX model host; `modelscope` works from mainland China, `huggingface` elsewhere |
| `SEAL` | `true` | Enable seal recognition |
| `ORIENTATION` / `UNWARP` | `false` | Enable document orientation classification / dewarping (slower, more memory) |

## Gotchas (these cost us a few hours)

1. **vLLM must run with `--trust-request-mm-kwargs`.** PaddleX sends per-request `mm_processor_kwargs`; without the flag vLLM returns `400 ... per-request mm_processor_kwargs are disabled by default`.
2. **The served model name must match what PaddleX sends.** PaddleX asks for `PaddleOCR-VL-1.6-0.9B`; if vLLM is served as `PaddleOCR-VL-1.6` you must pass `vl_rec_api_model_name="PaddleOCR-VL-1.6"` (already wired in `pipeline/server.py`). Otherwise: `404 ... The model PaddleOCR-VL-1.6-0.9B does not exist`.
3. **Set `PADDLE_PDX_MODEL_SOURCE=modelscope` in China.** PaddleX defaults to HuggingFace and will hang on a blocked network; the layout model then never downloads.
4. **Docker Hub is not reachable from many Chinese networks.** Pull via `docker.m.daocloud.io/vllm/vllm-openai:latest` and retag, or set `VLLM_IMAGE` accordingly.
5. **Keep layout on CPU.** `PADDLE_DEVICE=gpu` needs a community-built GB10 Paddle wheel (see [sarthaknimbalkar/dgx-spark-paddlepaddle-gpu](https://github.com/sarthaknimbalkar/dgx-spark-paddlepaddle-gpu) and [n7tequila/paddleocr-gb10](https://github.com/n7tequila/paddleocr-gb10)); the official wheel does not support sm_121.

## Related projects

- [PaddlePaddle/PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) — model and pipeline
- [vllm-project/vllm](https://github.com/vllm-project/vllm) — VLM serving
- [MindrLabs/document-ocr-cjk-tables](https://github.com/MindrLabs/document-ocr-cjk-tables) — independent CJK table benchmark and the 4.04 s/page Spark reference
- [n7tequila/paddleocr-gb10](https://github.com/n7tequila/paddleocr-gb10) — GB10 image built on a community PaddlePaddle GPU wheel (15 s/page, `paddle_dynamic`)
- [BreezeHavana/paddleocr-vl-image-for-dgx-spark](https://github.com/BreezeHavana/paddleocr-vl-image-for-dgx-spark) — arm64 image with vLLM 0.10.2, distributed via Baidu netdisk
- [sarthaknimbalkar/dgx-spark-paddlepaddle-gpu](https://github.com/sarthaknimbalkar/dgx-spark-paddlepaddle-gpu) — GB10 PaddlePaddle source build + wheel

## 中文速查

- 模型：PaddleOCR-VL-1.6（0.9B），OmniDocBench v1.6 综合 96.34
- 结构：vLLM（GPU，arm64）跑 VLM；PaddleOCR/PaddleX（CPU）跑版面分析，输出 Markdown
- 实测：单页热请求 3.95–4.32 秒；vLLM 权重 1.7GiB，0.20 档约 24GB 统一内存
- 启动：`./scripts/download_model.sh && docker compose up -d --build`
- 三个坑：`--trust-request-mm-kwargs`、模型名对齐、`PADDLE_PDX_MODEL_SOURCE=modelscope`

## License

Repo code: MIT. PaddleOCR-VL weights: Apache-2.0. PaddleOCR/PaddleX: Apache-2.0. vLLM: Apache-2.0.
