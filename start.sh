#!/bin/sh
# Railway start command: collect static files, update the database, run the ASGI server (websockets included)
set -e
python manage.py collectstatic --noinput
python manage.py migrate --noinput
exec daphne -b 0.0.0.0 -p "${PORT:-8000}" --proxy-headers config.asgi:application
