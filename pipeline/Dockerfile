FROM python:3.12-slim

ARG PIP_INDEX_URL=https://pypi.org/simple

ENV DEBIAN_FRONTEND=noninteractive \
    PIP_NO_CACHE_DIR=1

# libgl1 + libglib are needed by opencv (imported by PaddleX).
RUN apt-get update && apt-get install -y --no-install-recommends \
      libgl1 libglib2.0-0 libgomp1 libsndfile1 curl \
    && rm -rf /var/lib/apt/lists/*

# PaddleOCR-VL pipeline client only:
#  - paddlepaddle: CPU wheel (official aarch64 wheel, no GPU/sm_121 needed)
#  - paddleocr/paddlex pinned to the versions validated with PaddleOCR-VL-1.6
RUN pip install -i ${PIP_INDEX_URL} --no-cache-dir \
      paddlepaddle==3.2.1 \
      "paddleocr[doc-parser]==3.7.0" \
      "paddlex[serving]==3.7.2" \
      fastapi uvicorn python-multipart

WORKDIR /app
COPY server.py /app/server.py

EXPOSE 8011
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8011"]
