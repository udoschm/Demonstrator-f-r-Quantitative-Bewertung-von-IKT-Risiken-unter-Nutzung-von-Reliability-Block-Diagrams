FROM python:3.13-slim

LABEL org.opencontainers.image.title="Demonstrator IKT-Risikobewertung mit Reliability Block Diagrams Demonstrator" \
      org.opencontainers.image.authors="Udo Schmidt" \
      org.opencontainers.image.description="Streamlit-Demonstrator zur IKT-Risikobewertung mit Reliability Block Diagrams"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    RBD_DATA_DIR=/app/data

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --upgrade pip \
    && python -m pip install -r requirements.txt

COPY app.py ./
COPY core ./core
COPY views ./views
COPY assets ./assets

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/data \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8501
VOLUME ["/app/data"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3)" || exit 1

CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]
