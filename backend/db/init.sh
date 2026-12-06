#!/bin/sh
# Runs once on first container start: schema into both DBs, seeds into the app DB only.
set -e
run() { psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$1" -f "$2"; }

psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -c "CREATE DATABASE ${POSTGRES_DB}_test"

for db in "$POSTGRES_DB" "${POSTGRES_DB}_test"; do
  for f in /migrations/*.sql; do run "$db" "$f"; done
done

for f in /seeds/*.sql; do
  if [ -e "$f" ]; then run "$POSTGRES_DB" "$f"; fi
done
