# u-FIR hosted demo: one container serving the web app and the API.
# Build: the React app is compiled in the first stage and copied next to the Python backend.

FROM node:24-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
# libgomp1: LightGBM. libglib2.0-0 / libgl1: OpenCV for the text reader. openssl: unlocks the data bundle.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgomp1 libglib2.0-0 libgl1 openssl \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/pyproject.toml backend/pyproject.toml
COPY backend/ufir backend/ufir
RUN pip install --no-cache-dir -e ./backend
COPY data/reference data/reference
COPY deploy deploy
COPY --from=web /web/dist frontend/dist
# Load the text reader once at build time so the first upload is not slow.
RUN cd backend && python -c "from ufir.scan import _engine; _engine()" || true
# Hugging Face runs the container as user 1000; give that user the folders the app writes to.
RUN chmod +x deploy/start.sh \
 && useradd -m -u 1000 user \
 && mkdir -p data && chown -R user /app
USER user
ENV PYTHONUNBUFFERED=1
EXPOSE 7860
CMD ["sh", "deploy/start.sh"]
