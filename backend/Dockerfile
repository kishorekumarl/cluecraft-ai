FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir \
    "alembic>=1.13.0" \
    "asyncpg>=0.29.0" \
    "bcrypt>=4.0.0" \
    "fastapi>=0.115.0" \
    "greenlet>=3.0.0" \
    "langchain-anthropic>=0.3.0" \
    "langchain-core>=0.3.0" \
    "langchain-google-genai>=2.0.0" \
    "langchain-openai>=0.2.0" \
    "langgraph>=0.2.0" \
    "pydantic>=2.0.0" \
    "pyjwt>=2.8.0" \
    "python-dotenv>=1.0.0" \
    "slowapi>=0.1.9" \
    "sqlalchemy>=2.0.0" \
    "sympy>=1.13.0" \
    "uvicorn[standard]>=0.30.0"

COPY . .
RUN chmod +x /app/entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
