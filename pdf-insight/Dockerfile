# Lightweight Docker image for running pdf-insight
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

# Copy only requirements first to leverage Docker cache
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy package sources
COPY . /workspace

ENV PYTHONPATH=/workspace/src

EXPOSE 8501

# Default command: run Streamlit app
CMD ["streamlit", "run", "src/pdf_insight/streamlit_app.py", "--server.port=8501", "--server.address=0.0.0.0"]
