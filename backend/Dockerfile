# Build from the repository root:  docker build -f backend/Dockerfile .
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# The code finds ml_artifacts/ and data/ relative to the project root, so keep the repo layout:
#   /srv/sepsiswatch/backend  (code)   /srv/sepsiswatch/ml_artifacts  (mounted)
WORKDIR /srv/sepsiswatch/backend

# 1) CPU-only PyTorch. The default Linux wheel pulls ~2 GB of CUDA libraries you do not need.
ARG TORCH_SPEC=torch
RUN pip install --index-url https://download.pytorch.org/whl/cpu "${TORCH_SPEC}"

# 2) everything else (torch and Windows-only packages are filtered out of your pip freeze)
COPY backend/requirements.txt /tmp/requirements.txt
RUN grep -viE '^(torch|torchvision|torchaudio|nvidia-|triton|pywin32|colorama)' /tmp/requirements.txt > /tmp/req.txt \
 && pip install -r /tmp/req.txt

COPY backend/ /srv/sepsiswatch/backend/
RUN sed -i 's/\r$//' docker-entrypoint.sh && chmod +x docker-entrypoint.sh \
 && useradd --create-home --uid 10001 app && chown -R app /srv/sepsiswatch
USER app

EXPOSE 8000
ENTRYPOINT ["./docker-entrypoint.sh"]