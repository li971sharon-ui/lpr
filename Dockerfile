FROM python:3.12-slim-bookworm AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH=/app/.venv/bin:$PATH
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libgomp1 && rm -rf /var/lib/apt/lists/*
COPY *requirements.txt ./
RUN python -m venv .venv && .venv/bin/python -m pip install --no-cache-dir --only-binary=:all: -r requirements.txt
COPY models .venv/plate-models/
COPY vision.py plate_layout.py scripts_ocr.py regional.py regional_data.py ./
COPY static/ static/
RUN useradd --create-home --uid 10001 platewise && mkdir /data && chown platewise:platewise /data
ENV PLATEWISE_DATA=/data
USER platewise
RUN python -c "import vision,scripts_ocr,regional; [regional.session(k) for k in regional.DIGESTS]; [vision._model(k) for k in vision.DIGESTS]; scripts_ocr._model()"
FROM base AS test
USER root
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
USER platewise
COPY *.py ./
COPY deploy/active_directory.py deploy/directory.example.json deploy/
RUN python -m unittest -v
FROM base AS app
COPY *.py ./
HEALTHCHECK --interval=30s --timeout=4s CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8765/health',timeout=3)"
CMD ["python","server.py"]
