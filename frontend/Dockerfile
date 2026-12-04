FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app

# Install frontend dependencies only.
COPY frontend/requirements.txt /tmp/requirements.txt

RUN python -m pip install --upgrade pip \
    && python -m pip install -r /tmp/requirements.txt

# Create a non-root application user.
RUN groupadd --system procureai \
    && useradd --system \
       --gid procureai \
       --create-home procureai

# Copy only the frontend application and configuration.
COPY --chown=procureai:procureai frontend /app/frontend

COPY --chown=procureai:procureai .streamlit /app/.streamlit

USER procureai

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3).read()" || exit 1

CMD ["python", "-m", "streamlit", "run", "frontend/app.py", "--server.address=0.0.0.0", "--server.port=8501"]