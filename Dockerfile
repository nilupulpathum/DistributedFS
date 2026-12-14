FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements-dev.txt ./
RUN python -m pip install --no-cache-dir -r requirements-dev.txt
COPY pyproject.toml requirements.txt compose.yaml ./
COPY src/ src/
RUN python -m pip install --no-cache-dir --no-deps .
COPY config/ config/
COPY tests/ tests/
COPY scripts/ scripts/
EXPOSE 8000
CMD ["python", "-m", "distributedfs.runtime"]
