#!/bin/sh
set -e

# Scaffold mode: generate migrations on first run.
# Once the schema is stable, version-control the produced files under
# backend/tournament/migrations/ and drop the makemigrations line.
python manage.py makemigrations tournament --noinput || true
python manage.py migrate --noinput

exec daphne -b 0.0.0.0 -p 8000 config.asgi:application
