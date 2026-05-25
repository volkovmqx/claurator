#!/bin/bash
# Login to Claude CLI inside the Docker container
set -e

echo "Opening interactive shell for Claude login..."
echo "Run: claude login"
echo ""

docker compose exec claurator claude login
