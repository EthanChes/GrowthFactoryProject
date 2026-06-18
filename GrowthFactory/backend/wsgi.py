"""WSGI entrypoint. `flask --app wsgi run` and gunicorn both import `app`."""
from app import create_app

app = create_app()
