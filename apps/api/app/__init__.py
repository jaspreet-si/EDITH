"""FastAPI application package.

The application is built by :func:`apps.api.app.main.create_app`. Nothing here constructs
an app, a database engine or a client at import time: tests build their own application
with overridden settings, and import-time side effects would make that impossible.
"""
