"""Configuración de la app 'cuentas' (Django la lee al arrancar)."""
from django.apps import AppConfig


class CuentasConfig(AppConfig):
    name = 'cuentas'
    verbose_name = 'Cuentas de usuario'
