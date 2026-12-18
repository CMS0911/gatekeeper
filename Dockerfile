FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    GATEKEEPER_TODAY=2026-12-18

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# LLM 없이 판문·테스트만 확인: docker run --rm gatekeeper --dry-run
ENTRYPOINT ["python", "run.py"]
CMD ["--dry-run"]
