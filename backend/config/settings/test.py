from .base import *  # noqa: F401,F403
import tempfile

from .base import env

# PostgreSQL real también en tests (regla del proyecto: sin SQLite).
DEBUG = False
SECRET_KEY = env('SECRET_KEY', default='insecure-test-key-not-for-production')
ALLOWED_HOSTS = ['testserver', 'localhost']
DATABASES = {'default': env.db('DATABASE_URL')}
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
TEST_RUNNER = 'shared.test_runner.StrictClockRunner'
# Base de pruebas propia por sesión/worktree: dos corridas a la vez sobre `test_<base>` se pisan
# (create/destroy simultáneos). Opcional; sin la variable, Django usa `test_<base>`.
DATABASES['default']['TEST'] = {'NAME': env('TEST_DATABASE_NAME', default=None)}
# Archivos clínicos de las pruebas en un directorio temporal (las pruebas que escriben usan uno propio).
CLINICAL_FILES_ROOT = tempfile.mkdtemp(prefix='clinical-files-test-')
