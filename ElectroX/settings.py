"""
Configuración de ElectroX: apps, base de datos, plantillas, correo, etc.
Documentación: https://docs.djangoproject.com/en/6.0/ref/settings/
"""

import os
from pathlib import Path

# Carpeta raíz del proyecto (donde está manage.py)
BASE_DIR = Path(__file__).resolve().parent.parent


def _cargar_archivo_env(ruta):
    """Lee el archivo .env y guarda cada NOMBRE=valor como variable de entorno.
    Ahí van los datos secretos como la clave de Gmail (no se sube a GitHub)."""
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding='utf-8').splitlines():
        linea = linea.strip()
        if linea and not linea.startswith('#') and '=' in linea:
            nombre, valor = linea.split('=', 1)
            os.environ.setdefault(nombre.strip(), valor.strip().strip('"').strip("'"))


_cargar_archivo_env(BASE_DIR / '.env')


# SEGURIDAD

# Clave para firmar sesiones y CSRF. En producción se toma de una variable de entorno.
SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY',
    'django-insecure-iz1j+3h2owb+u2y)zoto2wm$ekm(@d+0esu#sd$r7(&$7*zs98',
)

# DEBUG muestra los errores en detalle, solo sirve para desarrollar
DEBUG = os.environ.get('DJANGO_DEBUG', 'True') == 'True'

ALLOWED_HOSTS = ['127.0.0.1', 'localhost']


# APLICACIONES
INSTALLED_APPS = [
    # Las que trae Django
    'django.contrib.admin',         # panel /admin/
    'django.contrib.auth',          # usuarios y contraseñas
    'django.contrib.contenttypes',
    'django.contrib.sessions',      # sesiones
    'django.contrib.messages',      # mensajes que salen arriba de la página
    'django.contrib.staticfiles',   # css, imágenes y js
    'django.contrib.humanize',      # formato de números (intcomma)

    # Las mías
    'tienda',    # catálogo, carrito, pedidos y biblioteca
    'cuentas',   # registro, login y logout
]


# MIDDLEWARE (capas por las que pasa cada petición, el orden importa)
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',               # protección CSRF en formularios
    'django.contrib.auth.middleware.AuthenticationMiddleware', # agrega request.user
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'ElectroX.urls'


# PLANTILLAS
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        # Aquí está base.html, que tiene el menú y el pie de página
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            # Variables que llegan a todas las plantillas
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',          # {{ user }}
                'django.contrib.messages.context_processors.messages',  # {{ messages }}
                'tienda.context_processors.carrito',                    # {{ cantidad_carrito }}
            ],
        },
    },
]

WSGI_APPLICATION = 'ElectroX.wsgi.application'


# BASE DE DATOS (MySQL de Laragon, conectado con PyMySQL)
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': 'ElectroX',
        'USER': 'root',
        'PASSWORD': '',              # Laragon trae root sin contraseña
        'HOST': '127.0.0.1',
        'PORT': '3306',
        'OPTIONS': {
            'charset': 'utf8mb4',    # para tildes, eñes y emojis
            # Quité el cifrado porque la BD está en el mismo PC y hacía lenta
            # cada conexión (lo vi en la prueba CP-020). Se activa con DB_SSL=True.
            'ssl_disabled': os.environ.get('DB_SSL', 'False') != 'True',
        },
    }
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# CONTRASEÑAS (reglas al registrarse)
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},  # que no se parezca al usuario
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},           # mínimo 8 caracteres
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},          # que no sea muy común
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},         # que no sea solo números
]


# LOGIN Y LOGOUT
# Página de login para los que no tienen sesión (esto arregló la NC-001)
LOGIN_URL = '/accounts/login/'
LOGIN_REDIRECT_URL = 'inicio'
LOGOUT_REDIRECT_URL = 'inicio'


# IDIOMA Y HORA
LANGUAGE_CODE = 'es-co'
TIME_ZONE = 'America/Bogota'
USE_I18N = True
USE_TZ = True


# ARCHIVOS ESTÁTICOS
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'


# ARCHIVOS SUBIDOS
# Públicos: portadas y muestras de 30 segundos
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Privados: las canciones completas. No tienen URL, solo se descargan
# desde la vista archivo_cancion si el usuario las compró.
ARCHIVOS_PRIVADOS_ROOT = BASE_DIR / 'privado'


# CORREO
# Si en el .env están el usuario y la contraseña de aplicación de Gmail, los
# correos se envían de verdad. Si no, solo se muestran en la terminal.
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '').replace(' ', '')  # Google la da con espacios
if EMAIL_HOST_USER and EMAIL_HOST_PASSWORD:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_HOST = os.environ.get('EMAIL_HOST', 'smtp.gmail.com')
    EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '587'))
    EMAIL_USE_TLS = True
    EMAIL_TIMEOUT = 20
    # Gmail solo deja enviar con la misma cuenta
    DEFAULT_FROM_EMAIL = f'ElectroX <{EMAIL_HOST_USER}>'
else:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
    DEFAULT_FROM_EMAIL = 'ElectroX <no-responder@electrox.com>'


# DATOS DE LA TIENDA
CANCIONES_POR_PAGINA = 12

# Tamaño máximo de los archivos que sube el admin (MB)
MAX_MB_PORTADA = 5
MAX_MB_AUDIO = 25
