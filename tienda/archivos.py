"""
=====================================================================
 ElectroX - Manejo de archivos subidos (tienda/archivos.py)
=====================================================================

Aquí están las piezas que usan los campos de archivo del modelo Cancion:

1. AlmacenamientoPrivado
   Por defecto Django guarda los archivos en MEDIA_ROOT, que es PÚBLICO
   (cualquiera con el enlace los descarga). Las canciones completas son
   lo que el cliente paga, así que se guardan en otra carpeta
   (ARCHIVOS_PRIVADOS_ROOT) que no tiene dirección web. Solo se entregan
   mediante una vista que revisa la compra.

2. ValidadorTamano
   Rechaza archivos más grandes que un límite, para no llenar el disco.

¿Por qué @deconstructible?
   Django guarda en las migraciones cómo se construye cada campo. Para
   poder escribir "ValidadorTamano(5)" dentro de una migración, la clase
   debe saber "deconstruirse" (decir con qué argumentos se creó).
"""
import os

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


class AlmacenamientoPrivado(FileSystemStorage):
    """Guarda archivos en ARCHIVOS_PRIVADOS_ROOT, una carpeta sin URL pública."""

    # Se leen de settings cada vez (propiedades) y no al arrancar; así las
    # pruebas pueden cambiar la carpeta con override_settings.
    @property
    def base_location(self):
        return settings.ARCHIVOS_PRIVADOS_ROOT

    @property
    def location(self):
        return os.path.abspath(self.base_location)

    def url(self, name):
        """
        Un archivo privado no tiene dirección pública. Cuando algo pide su
        URL (por ejemplo el formulario del admin, que muestra un enlace al
        archivo actual) se devuelve la ruta de la vista archivo_privado_admin,
        que solo deja pasar a administradores. Los clientes reciben la canción
        por otra vista (archivo_cancion), que verifica la compra.
        """
        # Se importa aquí para evitar una importación circular al arrancar.
        from django.urls import reverse
        return reverse('archivo_privado_admin', args=[name])


@deconstructible
class ValidadorTamano:
    """Valida que un archivo no supere `max_mb` megabytes."""

    def __init__(self, max_mb):
        self.max_mb = max_mb

    def __call__(self, archivo):
        if archivo.size > self.max_mb * 1024 * 1024:
            raise ValidationError(f'El archivo pesa más de {self.max_mb} MB.')

    def __eq__(self, otro):
        # Necesario para que makemigrations no cree migraciones repetidas.
        return isinstance(otro, ValidadorTamano) and self.max_mb == otro.max_mb
