FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends gcc python3-dev && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --user -r requirements.txt
COPY core/ /app/
COPY skills/ /app/skills/
ENV PATH=/root/.local/bin:$PATH
ENV PYTHONPATH=/app
CMD ["python", "daemon.py"]
