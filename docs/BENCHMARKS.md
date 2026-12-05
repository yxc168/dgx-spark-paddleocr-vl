# Benchmarks

All numbers measured on **2026-12-05** on a single DGX Spark.

## Environment

| Item | Value |
|---|---|
| Host | NVIDIA DGX Spark (GB10), aarch64 |
| Unified memory | 119.7 GiB |
| Driver / CUDA | 580.178.04 / 13.0 |
| vLLM | 0.1.dev26393+gf247de72b (arm64, torch 2.14.0+cu132) |
| PaddleOCR / PaddleX | 3.7.0 / 3.7.2 |
| PaddlePaddle | 3.2.1 (CPU) |
| Model | PaddleOCR-VL-1.6 (1.8 GB safetensors) |
| Layout model | PP-DocLayoutV3 (131 MB, CPU) |
| Page | `paddleocr_vl_demo.png`, 2.3 MB newspaper scan |

## Latency

Sequential requests, one page each. "Warm" excludes the first request after
pipeline initialization.

| Stage | Seconds |
|---|---|
| vLLM model load | 4.0 |
| First request after start via Compose (pipeline init + page) | 12.0 |
| Warm request via Compose 1 | 4.86 |
| Warm request via Compose 2 | 4.72 |
| Warm request, manual pipeline, idle box | 3.95–4.32 |

A reference point: [MindrLabs' CJK table benchmark](https://github.com/MindrLabs/document-ocr-cjk-tables)
reports **4.04 s/page** for PaddleOCR-VL-1.6 on DGX Spark with 16 requests in
flight, layout on CPU. Our single-request warm numbers are in the same range.

## Memory

| Item | Value |
|---|---|
| vLLM container memory (cgroup) | 4.7 GiB |
| API container memory (cgroup) | 0.9 GiB |
| vLLM reservation at `--gpu-memory-utilization 0.20` | ~24 GB |
| System memory available afterwards (35B LLM already resident) | ~17 GB |

The reservation is the knob that matters when sharing the box: 0.20 × 119.7 GiB
≈ 24 GB. Lower it to 0.15 if another large model is running.

## Notes

- These are single-page, single-request numbers, not a throughput benchmark.
- Layout runs on CPU by design (no official PaddlePaddle GPU wheel for sm_121).
- Enabling orientation classification and dewarping (`ORIENTATION=true`,
  `UNWARP=true`) adds preprocessing time and memory.
- Markdown image placeholders (`imgs/...`) are emitted but the images are not
  written by default; set `visualize: true` on `/layout-parsing` if you need them.
