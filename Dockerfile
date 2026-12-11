FROM python:3.11-slim

WORKDIR /app

# stdlib only — nothing to install
COPY doc2schema.py /app/doc2schema.py

# run unprivileged
RUN useradd --create-home --uid 1001 appuser && chown -R appuser:appuser /app
USER appuser

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# MCP server over stdio.
# Must start with NO secrets configured and still answer initialize + tools/list,
# so the offline heuristic extractor has to stay the default path.
CMD ["python", "/app/doc2schema.py"]
