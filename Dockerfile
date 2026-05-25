FROM python:3.12-slim

RUN apt-get update && \
    apt-get install -y --no-install-recommends curl cron ca-certificates && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

# Install Node.js (required for Claude CLI)
RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - && \
    apt-get install -y nodejs && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

# Install Claude CLI
RUN npm install -g @anthropic-ai/claude-code

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src/ ./src/
RUN pip install --no-cache-dir .

COPY scripts/docker-entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

VOLUME ["/app/config", "/app/output", "/app/data"]

ENTRYPOINT ["/entrypoint.sh"]
CMD ["cron", "-f"]
