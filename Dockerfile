# Public web app: builds the dashboard, then serves it with the API on one port.
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR=/tmp/matplotlib COMPTHESIS_PUBLIC=1
COPY requirements-web.txt ./
RUN pip install --no-cache-dir -r requirements-web.txt
COPY api/ api/
COPY compthesis/ compthesis/
COPY data/ data/
COPY --from=web /web/dist web/dist
RUN useradd --system app
USER app
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn api.app:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
