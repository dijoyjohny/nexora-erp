"""Explicit isolated SQLite unit-test fallback; never a deployed ERP database."""
from .settings import *
DATABASES={'default':{'ENGINE':'django.db.backends.sqlite3','NAME':':memory:'}}
SECRET_KEY='test-only-local-key-not-for-production'
