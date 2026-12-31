FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8080 \
    W03_DATA_DIR=/data

WORKDIR /app

COPY config.py gemini.py tools.py pipeline.py server.py releases.json ./

RUN useradd --create-home --shell /bin/false appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /app /data

USER appuser

# state.json (kill switch/rollback), cache, trace, feedback, DLQ, alert
VOLUME ["/data"]

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=3)" || exit 1

CMD ["python", "-B", "server.py"]
