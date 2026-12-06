#!/bin/sh
# Reload seeds/*.csv into the running app DB. All-or-nothing: on any error the old data stays.
cd "$(dirname "$0")/.." && docker compose exec -T db \
  psql -q -v ON_ERROR_STOP=1 --single-transaction -U postgres -d creditcardrec -f /seeds/001_load_csv.sql
