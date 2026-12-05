# Troubleshooting

## `404 ... The model PaddleOCR-VL-1.6-0.9B does not exist. Valid aliases: PaddleOCR-VL-1.6`

PaddleX asks vLLM for the internal model name `PaddleOCR-VL-1.6-0.9B`, but vLLM
was served as `PaddleOCR-VL-1.6`. Fix one of:

- keep `--served-model-name=PaddleOCR-VL-1.6` and set
  `VLLM_MODEL=PaddleOCR-VL-1.6` (the API container already does this), or
- serve vLLM with `--served-model-name=PaddleOCR-VL-1.6-0.9B`.

## `400 ... Per-request mm_processor_kwargs are disabled by default`

PaddleX sends per-request multimodal preprocessing kwargs. Start vLLM with
`--trust-request-mm-kwargs` (already in `docker-compose.yml`).

## PaddleX hangs downloading `PP-DocLayoutV3`

Default model source is HuggingFace. On a network where HF is blocked, set:

```yaml
environment:
  PADDLE_PDX_MODEL_SOURCE: modelscope
  PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK: "True"
```

## `docker pull` cannot reach Docker Hub

Use a mirror and retag, or set `VLLM_IMAGE`:

```bash
docker pull docker.m.daocloud.io/vllm/vllm-openai:latest
docker tag  docker.m.daocloud.io/vllm/vllm-openai:latest vllm/vllm-openai:latest
```

## `unknown flag: --trust-request-mm-kwargs`

The vLLM build is too old for PaddleOCR-VL. Use a newer multi-arch image
(`vllm/vllm-openai:latest`) or a build that includes
`PaddleOCRVLForConditionalGeneration`.

## vLLM exits at boot with `No available memory for the cache blocks`

Lower `GPU_MEM_UTIL` (e.g. 0.20 → 0.15) or lower `--max-model-len` to 8192.
On GB10, page cache and unified memory are shared; `sync; echo 3 >
/proc/sys/vm/drop_caches` can help after a large image pull.

## Layout on GPU?

Not supported by the official PaddlePaddle wheel for sm_121. Community builds:

- https://github.com/sarthaknimbalkar/dgx-spark-paddlepaddle-gpu
- https://github.com/n7tequila/paddleocr-gb10

CPU layout is what this repo validates.
