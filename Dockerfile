FROM debian:bookworm-slim AS whisper-build
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential ca-certificates cmake git \
    && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch v1.9.6 https://github.com/ggml-org/whisper.cpp /src \
    && cmake -S /src -B /build -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF \
       -DGGML_NATIVE=OFF -DWHISPER_BUILD_TESTS=OFF \
    && cmake --build /build --target whisper-cli --parallel 2

FROM python:3.12-slim-bookworm AS python-build
COPY --from=ghcr.io/astral-sh/uv:0.7.19 /uv /usr/local/bin/uv
WORKDIR /srv/taalgen
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 taalgen
WORKDIR /srv/taalgen
COPY --from=whisper-build /build/bin/whisper-cli /usr/local/bin/
COPY --from=python-build /srv/taalgen/.venv ./.venv
ENV PATH="/srv/taalgen/.venv/bin:${PATH}" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY app ./app
COPY engine ./engine
COPY data/lexicon.json ./data/lexicon.json
COPY data/tals/teentaal.json ./data/tals/teentaal.json
RUN install -d -o taalgen -g taalgen eval && whisper-cli --help >/dev/null 2>&1
USER taalgen
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
