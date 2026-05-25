#!/bin/sh
set -e

CRON_SCHEDULE="${CRON_SCHEDULE:-0 */3 * * *}"

# Write crontab
echo "${CRON_SCHEDULE} claurator run --config /app/config/config.yml >> /var/log/claurator.log 2>&1" > /etc/cron.d/claurator
chmod 0644 /etc/cron.d/claurator
crontab /etc/cron.d/claurator

# Pass environment to cron jobs
env | grep -E '^(CLAURATOR_|PATH|HOME)' >> /etc/environment

touch /var/log/claurator.log

echo "Claurator started. Schedule: ${CRON_SCHEDULE}"
echo "Run 'docker compose exec claurator claurator run' for immediate execution."

exec "$@"
