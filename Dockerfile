FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8

# Noto fonts give correct Devanagari (Hindi) shaping inside Chromium; libatomic1 is needed by Playwright's Node driver.
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 fonts-noto-core fonts-noto-ui-core \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && playwright install --with-deps chromium

COPY . .

EXPOSE 8501
# Judge mode: run the test-suite, then regenerate + mutation-test + regrade offline (no API keys needed).
CMD ["sh", "-c", "python -m pytest -q && python -m chhallens.cli reproduce --pairs 30"]
