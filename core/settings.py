"""Configurações do Django para o PI Vacas Leiteiras (valores sensíveis vêm do .env)."""

from pathlib import Path
import os
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


# DEBUG é desligado por padrão: ligue explicitamente com DEBUG=True no .env (só em desenvolvimento).
DEBUG = os.getenv('DEBUG', 'False').lower() in ('1', 'true', 'yes')

# Em desenvolvimento (DEBUG=True) existe um fallback; fora dele a SECRET_KEY é obrigatória.
SECRET_KEY = os.getenv('SECRET_KEY')
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = 'django-insecure-dev-only-key'
    else:
        raise ImproperlyConfigured('Defina SECRET_KEY no .env (ou DEBUG=True para desenvolvimento).')

# Lista separada por vírgula. Com DEBUG=True o Django já aceita localhost sem isto.
ALLOWED_HOSTS = [h.strip() for h in os.getenv('ALLOWED_HOSTS', '').split(',') if h.strip()]


INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'contas',
    'dashboard',
    'rebanho',
    'colares',
    'ordenhas',
    'relatorios',
    'configuracoes',
    'usuarios',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    # Popula request.supabase_user a partir da sessão (ver contas/session.py).
    # Independente do AuthenticationMiddleware acima, que cuida só do /admin.
    'contas.middleware.SupabaseUserMiddleware',
]

ROOT_URLCONF = 'core.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        # base.html e os parciais compartilhados entre apps ficam em /templates.
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'core.wsgi.application'


# Banco de dados: Postgres do Supabase.
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'HOST': os.getenv('DB_HOST'),
        'NAME': os.getenv('DB_NAME', 'postgres'),
        'USER': os.getenv('DB_USER', 'postgres'),
        'PORT': os.getenv('DB_PORT', '5432'),
        'PASSWORD': os.getenv('DB_PASSWORD'),
    }
}


# Supabase Auth
# https://supabase.com/docs/guides/auth -- painel do projeto > Settings > API.
# Usado por contas/supabase_auth.py para login, perfil e gestão de usuários via REST (sem SDK).
SUPABASE_URL = os.getenv('SUPABASE_URL', '').rstrip('/')
SUPABASE_ANON_KEY = os.getenv('SUPABASE_ANON_KEY', '')
# Chave secreta (service_role) — NUNCA expor ao navegador nem versionar. Só é usada
# para excluir a conta do usuário (rota /admin do Auth); sem ela, a exclusão fica desativada.
SUPABASE_SERVICE_ROLE_KEY = os.getenv('SUPABASE_SERVICE_ROLE_KEY', '')


AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Sao_Paulo'
USE_I18N = True
USE_TZ = True


STATIC_URL = 'static/'

# CSS do projeto vive em /static; os apps continuam podendo ter seus próprios estáticos.
STATICFILES_DIRS = [BASE_DIR / 'static']

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
