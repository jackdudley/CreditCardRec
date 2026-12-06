#!/bin/sh
# Runs once on first container start: schema into both DBs, seeds into the app DB only.
set -e
run() { db=$1; shift; psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$db" "$@"; }

run postgres -c "CREATE DATABASE ${POSTGRES_DB}_test"

for db in "$POSTGRES_DB" "${POSTGRES_DB}_test"; do
  for f in /migrations/*.sql; do run "$db" -f "$f"; done
done

for f in /seeds/*.sql; do
  if [ -e "$f" ]; then run "$POSTGRES_DB" --single-transaction -f "$f"; fi
done
