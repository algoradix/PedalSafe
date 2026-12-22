# PedalSafe on Google Cloud Run: the Street Network is built into the image,
# so an instance only loads it at startup (see docs/deploy.md).

FROM python:3.13-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /venv
ENV PATH=/venv/bin:$PATH
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY scripts/ scripts/
COPY road_data/nyc_road_data.geojson road_data/
RUN python -m scripts.build_network


FROM python:3.13-slim
ENV PATH=/venv/bin:$PATH PYTHONUNBUFFERED=1
COPY --from=build /venv /venv
WORKDIR /app
COPY main.py ./
COPY scripts/ scripts/
COPY templates/ templates/
COPY static/ static/
COPY --from=build /app/road_data/street_network.pickle road_data/
RUN useradd --system app
USER app
# One worker: each worker loads its own ~300 MiB copy of the Street Network.
# Threads serve concurrent requests; routing is quick (~10 ms).
CMD exec gunicorn --bind ":${PORT:-8080}" --workers 1 --threads 8 --timeout 0 main:app
