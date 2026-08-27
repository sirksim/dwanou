# Dwa Nou pipeline image.
#
# Ships every native dependency the pipeline needs so that a contributor
# never has to install ocrmypdf, Tesseract or Ghostscript by hand -- that
# install is the single biggest barrier to a first-time contribution,
# especially on Windows.
FROM debian:bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
        ocrmypdf \
        tesseract-ocr \
        tesseract-ocr-fra \
        ghostscript \
        pngquant \
        unpaper \
        python3 \
        python3-lxml \
        python3-yaml \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/dwanou
COPY src ./src
COPY schema ./schema
ENV PYTHONPATH=/opt/dwanou

WORKDIR /work
ENTRYPOINT ["python3", "-m", "src.cli"]
