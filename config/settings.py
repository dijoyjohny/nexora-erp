"""Local development settings. PostgreSQL is mandatory except for explicit portable tests."""
import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key
BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.environ.get('NEXORA_DEBUG', '1') == '1'
# A unique file survives local restarts; never commit it or use this setup in a cloud service.
secret=os.environ.get('NEXORA_SECRET_KEY')
if not secret:
    if not DEBUG: raise ImproperlyConfigured('Set NEXORA_SECRET_KEY before non-debug use.')
    secret_file=BASE_DIR/'.local-secret'
    try:
        with secret_file.open('x',encoding='utf-8') as f:f.write(get_random_secret_key())
    except FileExistsError:pass
    secret=secret_file.read_text(encoding='utf-8').strip()
SECRET_KEY=secret
ALLOWED_HOSTS=['127.0.0.1','localhost','testserver'] if DEBUG else [x.strip() for x in os.environ.get('NEXORA_ALLOWED_HOSTS','').split(',') if x.strip()]
INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django.contrib.staticfiles','rest_framework','operations']
MIDDLEWARE=['django.middleware.security.SecurityMiddleware','django.contrib.sessions.middleware.SessionMiddleware','django.middleware.common.CommonMiddleware','django.middleware.csrf.CsrfViewMiddleware','django.contrib.auth.middleware.AuthenticationMiddleware','django.middleware.clickjacking.XFrameOptionsMiddleware','operations.middleware.PilotHeaders']
ROOT_URLCONF='config.urls'
TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates','APP_DIRS':True,'OPTIONS':{'context_processors':['django.template.context_processors.request','django.contrib.auth.context_processors.auth']}}]
WSGI_APPLICATION='config.wsgi.application'
ASGI_APPLICATION='config.asgi.application'
DATABASES={'default':{'ENGINE':'django.db.backends.postgresql','NAME':os.environ.get('NEXORA_DB_NAME','nexora_erp'),'USER':os.environ.get('NEXORA_DB_USER','nexora_app'),'PASSWORD':os.environ.get('NEXORA_DB_PASSWORD',''),'HOST':os.environ.get('NEXORA_DB_HOST','127.0.0.1'),'PORT':os.environ.get('NEXORA_DB_PORT','5432'),'CONN_MAX_AGE':0}}
AUTH_PASSWORD_VALIDATORS=[{'NAME':'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},{'NAME':'django.contrib.auth.password_validation.MinimumLengthValidator','OPTIONS':{'min_length':12}},{'NAME':'django.contrib.auth.password_validation.CommonPasswordValidator'},{'NAME':'django.contrib.auth.password_validation.NumericPasswordValidator'}]
LANGUAGE_CODE='en-in'
TIME_ZONE='Asia/Kolkata'
USE_TZ=True
STATIC_URL='/static/'
STATIC_ROOT=BASE_DIR/'staticfiles'
DEFAULT_AUTO_FIELD='django.db.models.BigAutoField'
SESSION_COOKIE_NAME='nexora_django_session'
CSRF_COOKIE_NAME='nexora_django_csrf'
SESSION_COOKIE_AGE=43200
SESSION_COOKIE_HTTPONLY=True
SESSION_COOKIE_SAMESITE='Strict'
CSRF_COOKIE_SAMESITE='Strict'
SESSION_COOKIE_SECURE=not DEBUG
CSRF_COOKIE_SECURE=not DEBUG
X_FRAME_OPTIONS='DENY'
SECURE_CONTENT_TYPE_NOSNIFF=True
REST_FRAMEWORK={'DEFAULT_AUTHENTICATION_CLASSES':['rest_framework.authentication.SessionAuthentication'],'DEFAULT_PERMISSION_CLASSES':['rest_framework.permissions.IsAuthenticated'],'DEFAULT_RENDERER_CLASSES':['rest_framework.renderers.JSONRenderer'],'DEFAULT_THROTTLE_RATES':{'login':'8/minute','setup':'5/minute'}}
DATA_UPLOAD_MAX_MEMORY_SIZE=512000
