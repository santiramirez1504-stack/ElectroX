"""
=====================================================================
 ElectroX - Configuración general del proyecto (settings.py)
=====================================================================

Este archivo es el "panel de control" de Django. Aquí se define:
  - Qué aplicaciones forman el proyecto (INSTALLED_APPS).
  - Qué filtros pasan todas las peticiones (MIDDLEWARE).
  - Dónde están las plantillas HTML y los archivos estáticos (CSS).
  - A qué base de datos se conecta (MySQL en Laragon).
  - Idioma, zona horaria y rutas de inicio/cierre de sesión.

Django lee este archivo una sola vez cuando arranca el servidor
(`py manage.py runserver`) o cuando se ejecutan las pruebas.

Documentación oficial: https://docs.djangoproject.com/en/6.0/ref/settings/
"""

import os
from pathlib import Path

# BASE_DIR es la carpeta raíz del proyecto (donde está manage.py).
# Path(__file__) = este archivo -> .parent = carpeta ElectroX/ -> .parent = raíz.
# La usamos para construir rutas que funcionen en cualquier computador.
BASE_DIR = Path(__file__).resolve().parent.parent


def _cargar_archivo_env(ruta):
    """
    Lee el archivo .env (si existe) y carga sus valores como variables de
    entorno. Cada línea tiene la forma  NOMBRE=valor ; las líneas vacías y
    las que empiezan con # se ignoran.

    Así los datos secretos (por ejemplo la contraseña de aplicación de
    Gmail) quedan en .env, que está en .gitignore y NUNCA se sube a GitHub.
    setdefault: si la variable ya existe en el sistema, se respeta esa.
    """
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding='utf-8').splitlines():
        linea = linea.strip()
        if linea and not linea.startswith('#') and '=' in linea:
            nombre, valor = linea.split('=', 1)
            os.environ.setdefault(nombre.strip(), valor.strip().strip('"').strip("'"))


_cargar_archivo_env(BASE_DIR / '.env')


# ---------------------------------------------------------------------
# SEGURIDAD
# ---------------------------------------------------------------------

# SECRET_KEY se usa para firmar cookies de sesión y tokens CSRF.
# Buena práctica: en producción se lee de una variable de entorno para
# que la clave real NO quede publicada en GitHub. Si la variable no
# existe (entorno de desarrollo), se usa la clave de desarrollo.
SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY',
    'django-insecure-iz1j+3h2owb+u2y)zoto2wm$ekm(@d+0esu#sd$r7(&$7*zs98',
)

# DEBUG=True muestra errores detallados en el navegador. Útil para
# desarrollar, peligroso en producción (revela código y configuración).
# Para apagarlo: definir la variable de entorno DJANGO_DEBUG=False.
DEBUG = os.environ.get('DJANGO_DEBUG', 'True') == 'True'

# Dominios desde los que se permite abrir el sitio cuando DEBUG=False.
ALLOWED_HOSTS = ['127.0.0.1', 'localhost']


# ---------------------------------------------------------------------
# APLICACIONES
# ---------------------------------------------------------------------
# Un proyecto Django se divide en "apps", cada una con una responsabilidad.
INSTALLED_APPS = [
    # Apps que trae Django:
    'django.contrib.admin',         # Panel de administración (/admin/)
    'django.contrib.auth',          # Usuarios, contraseñas, permisos
    'django.contrib.contenttypes',  # Soporte interno de auth/admin
    'django.contrib.sessions',      # Sesiones (recordar quién inició sesión)
    'django.contrib.messages',      # Mensajes flash ("Canción añadida...")
    'django.contrib.staticfiles',   # Servir CSS, imágenes, JS
    'django.contrib.humanize',      # Filtros de formato (intcomma, etc.)

    # Apps propias de ElectroX:
    'tienda',    # Catálogo, carrito, pedidos, biblioteca
    'cuentas',   # Registro, inicio y cierre de sesión
]


# ---------------------------------------------------------------------
# MIDDLEWARE
# ---------------------------------------------------------------------
# Capas por las que pasa CADA petición antes de llegar a la vista y
# cada respuesta antes de volver al navegador. El orden importa.
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',           # Cabeceras de seguridad
    'django.contrib.sessions.middleware.SessionMiddleware',    # Carga la sesión
    'django.middleware.common.CommonMiddleware',               # Normaliza URLs
    'django.middleware.csrf.CsrfViewMiddleware',               # Protección CSRF en formularios
    'django.contrib.auth.middleware.AuthenticationMiddleware', # Agrega request.user
    'django.contrib.messages.middleware.MessageMiddleware',    # Mensajes flash
    'django.middleware.clickjacking.XFrameOptionsMiddleware',  # Evita que nos metan en un iframe
]

# Archivo con la tabla principal de rutas (URLs) del proyecto.
ROOT_URLCONF = 'ElectroX.urls'


# ---------------------------------------------------------------------
# PLANTILLAS (HTML)
# ---------------------------------------------------------------------
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        # Carpeta global de plantillas: aquí vive base.html, la plantilla
        # "madre" que comparten todas las pantallas (menú, pie de página).
        'DIRS': [BASE_DIR / 'templates'],
        # Además busca en la carpeta templates/ de cada app.
        'APP_DIRS': True,
        'OPTIONS': {
            # Los "context processors" agregan variables a TODAS las plantillas.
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


# ---------------------------------------------------------------------
# BASE DE DATOS
# ---------------------------------------------------------------------
# MySQL 8.4 que trae Laragon. El conector es PyMySQL (se activa en
# ElectroX/__init__.py). Al ejecutar pruebas, Django crea una base
# temporal llamada test_ElectroX y la borra al terminar.
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': 'ElectroX',
        'USER': 'root',
        'PASSWORD': '',              # Laragon trae root sin contraseña por defecto
        'HOST': '127.0.0.1',
        'PORT': '3306',
        'OPTIONS': {
            'charset': 'utf8mb4',    # Soporta tildes, eñes y emojis
            # MySQL 8 cifra la conexión (TLS) por defecto. Con la base de datos en
            # el MISMO computador (127.0.0.1) el cifrado no protege nada y cada
            # conexión tardaba ~36 ms en vez de ~9 ms (medido en la prueba CP-020).
            # En producción, con la base de datos en otro servidor, se activa con
            # la variable de entorno DB_SSL=True.
            'ssl_disabled': os.environ.get('DB_SSL', 'False') != 'True',
        },
    }
}

# Tipo de llave primaria automática para los modelos (id).
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# ---------------------------------------------------------------------
# CONTRASEÑAS
# ---------------------------------------------------------------------
# Reglas que debe cumplir una contraseña al registrarse. Django guarda
# las contraseñas cifradas con PBKDF2-SHA256 (nunca en texto plano).
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},  # No parecida al usuario
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},           # Mínimo 8 caracteres
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},          # No "12345678"
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},         # No solo números
]


# ---------------------------------------------------------------------
# INICIO / CIERRE DE SESIÓN
# ---------------------------------------------------------------------
# A dónde se envía a un visitante que intenta entrar a una página que
# exige sesión (@login_required). Esta ruta SÍ existe ahora, lo que
# corrige la no conformidad NC-001 (antes daba error 404).
LOGIN_URL = '/accounts/login/'
# A dónde ir después de iniciar sesión (si no venía de otra página).
LOGIN_REDIRECT_URL = 'inicio'
# A dónde ir después de cerrar sesión.
LOGOUT_REDIRECT_URL = 'inicio'


# ---------------------------------------------------------------------
# IDIOMA Y ZONA HORARIA
# ---------------------------------------------------------------------
LANGUAGE_CODE = 'es-co'          # Español de Colombia (admin y mensajes en español)
TIME_ZONE = 'America/Bogota'     # Hora local para fechas de pedidos
USE_I18N = True                  # Activa traducciones
USE_TZ = True                    # Guarda fechas en UTC y las muestra en hora local


# ---------------------------------------------------------------------
# ARCHIVOS ESTÁTICOS (CSS, imágenes, JavaScript)
# ---------------------------------------------------------------------
STATIC_URL = 'static/'
# Carpeta global de estáticos: static/css/electrox.css
STATICFILES_DIRS = [BASE_DIR / 'static']
# Carpeta donde `collectstatic` reúne todo para producción.
STATIC_ROOT = BASE_DIR / 'staticfiles'


# ---------------------------------------------------------------------
# ARCHIVOS SUBIDOS (portadas y audios)
# ---------------------------------------------------------------------
# MEDIA: archivos PÚBLICOS que sube el administrador (portadas de álbum y
# muestras de audio de 30 s). Cualquiera puede verlos en /media/...
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Archivos PRIVADOS: las canciones completas. Esta carpeta NO tiene URL
# pública; solo se entregan a través de una vista que verifica que el
# usuario haya comprado la canción (ver tienda/views.py -> archivo_cancion).
ARCHIVOS_PRIVADOS_ROOT = BASE_DIR / 'privado'


# ---------------------------------------------------------------------
# CORREO ELECTRÓNICO
# ---------------------------------------------------------------------
# Dos modos, según si existen credenciales en el archivo .env:
#
#  1. CON credenciales (EMAIL_HOST_USER y EMAIL_HOST_PASSWORD en .env):
#     los correos se envían DE VERDAD por el servidor SMTP de Gmail.
#     EMAIL_HOST_PASSWORD debe ser una "contraseña de aplicación" de Google
#     (16 letras), NO la contraseña normal de la cuenta. Ver .env.ejemplo.
#
#  2. SIN credenciales: los correos NO se envían; se imprimen en la
#     terminal donde corre runserver (útil para desarrollar sin internet).
#
# SMTP = protocolo para enviar correos. El puerto 587 con TLS cifra la
# conexión con Gmail para que la contraseña no viaje en texto plano.
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '').replace(' ', '')  # Google la muestra con espacios
if EMAIL_HOST_USER and EMAIL_HOST_PASSWORD:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_HOST = os.environ.get('EMAIL_HOST', 'smtp.gmail.com')
    EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '587'))
    EMAIL_USE_TLS = True
    EMAIL_TIMEOUT = 20                      # Segundos máximos esperando a Gmail
    # Gmail solo permite enviar como la cuenta que inició sesión.
    DEFAULT_FROM_EMAIL = f'ElectroX <{EMAIL_HOST_USER}>'
else:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
    DEFAULT_FROM_EMAIL = 'ElectroX <no-responder@electrox.com>'


# ---------------------------------------------------------------------
# REGLAS DE NEGOCIO DE LA TIENDA
# ---------------------------------------------------------------------
# Cuántas canciones se muestran por página en el catálogo. Paginar evita
# enviar las 1000 canciones de una vez (corrección de NC-002).
CANCIONES_POR_PAGINA = 12

# Tamaño máximo de los archivos que sube el administrador (en megabytes).
MAX_MB_PORTADA = 5
MAX_MB_AUDIO = 25
