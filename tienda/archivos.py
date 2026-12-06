"""
Archivos de las canciones.
AlmacenamientoPrivado guarda las canciones completas en una carpeta sin URL,
así solo se descargan desde la vista que revisa la compra.
ValidadorTamano no deja subir archivos muy pesados.
"""
import os

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


class AlmacenamientoPrivado(FileSystemStorage):
    """Guarda en ARCHIVOS_PRIVADOS_ROOT (carpeta privada)."""

    # Lo leo de settings cada vez para que las pruebas puedan cambiar la carpeta
    @property
    def base_location(self):
        return settings.ARCHIVOS_PRIVADOS_ROOT

    @property
    def location(self):
        return os.path.abspath(self.base_location)

    def url(self, name):
        """
        Como no tiene URL pública, devuelvo la de archivo_privado_admin
        (solo admin). Los clientes la descargan por archivo_cancion.
        """
        from django.urls import reverse
        return reverse('archivo_privado_admin', args=[name])


@deconstructible
class ValidadorTamano:
    """Que el archivo no pese más de max_mb."""

    def __init__(self, max_mb):
        self.max_mb = max_mb

    def __call__(self, archivo):
        if archivo.size > self.max_mb * 1024 * 1024:
            raise ValidationError(f'El archivo pesa más de {self.max_mb} MB.')

    def __eq__(self, otro):
        # Sin esto makemigrations crea migraciones repetidas
        return isinstance(otro, ValidadorTamano) and self.max_mb == otro.max_mb
