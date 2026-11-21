"""Configuración de la app 'tienda' (Django la lee al arrancar)."""
from django.apps import AppConfig


class TiendaConfig(AppConfig):
    name = 'tienda'
    verbose_name = 'Tienda de música'   # Título de la sección en el admin
