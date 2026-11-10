FROM node:22-bookworm-slim@sha256:4b150b48b4116e2a22f2c39cc27025fbf4f153e2078fd3b14d159fdb5c7279da AS frontend
WORKDIR /build
COPY code/frontend/package.json code/frontend/package-lock.json ./
RUN npm ci
COPY code/frontend/ ./
RUN npm run build

FROM python:3.11-slim-bookworm@sha256:94a8fee35252d06ab75856f15f12c7bae67b10e8a6da93c7fded82b2610926cd
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080 CLIENT_IP_SOURCE=railway
WORKDIR /app/code/backend
COPY code/backend/requirements.lock.txt ./
RUN pip install --no-cache-dir -r requirements.lock.txt \
    && useradd --create-home --uid 10001 joinpal
COPY code/backend/app ./app
COPY code/database/schema.sql /app/code/database/schema.sql
COPY --from=frontend /build/dist /app/code/frontend/dist
COPY start.py ./start.py
USER joinpal
EXPOSE 8080
CMD ["python", "start.py"]
