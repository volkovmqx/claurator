#!/bin/bash
# Trigger an immediate curation run inside Docker
set -e
docker compose exec claurator claurator run --config /app/config/config.yml
