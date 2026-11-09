#!/bin/sh
set -e

# Run database migrations before starting the web server
if [ "$1" = "python" ] && [ "$2" = "manage.py" ] && [ "$3" = "runserver" ]; then
    echo "=== Running database migrations ==="
    python manage.py migrate --noinput
fi

exec "$@"

