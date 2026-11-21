"""
=====================================================================
 ElectroX - Usuarios en el panel de administración (cuentas/admin.py)
=====================================================================

Django ya registra el modelo User con su propio UserAdmin. Aquí lo
"des-registramos" y lo volvemos a registrar con una versión extendida
(herencia) que agrega columnas útiles para la tienda: tipo de usuario,
cuántas compras pagadas tiene y cuánto ha gastado.
"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from django.db.models import Count, Q, Sum
from django.utils.html import format_html

from tienda.models import Pedido

admin.site.unregister(User)


@admin.register(User)
class UsuarioAdmin(UserAdmin):
    list_display = ('username', 'first_name', 'last_name', 'email', 'tipo', 'compras', 'gastado', 'date_joined')
    list_filter = ('is_staff', 'is_active', 'date_joined')

    def get_queryset(self, request):
        pagado = Q(pedidos__estado=Pedido.Estado.PAGADO)
        return super().get_queryset(request).annotate(
            num_compras=Count('pedidos', filter=pagado),
            total_gastado=Sum('pedidos__total', filter=pagado),
        )

    @admin.display(description='Tipo', ordering='is_staff')
    def tipo(self, usuario):
        if usuario.is_staff:
            return format_html('<span class="ex-estado ex-estado-pagado">{}</span>', 'Administrador')
        return format_html('<span class="ex-estado ex-estado-pendiente">{}</span>', 'Cliente')

    @admin.display(description='Compras', ordering='num_compras')
    def compras(self, usuario):
        return usuario.num_compras

    @admin.display(description='Total gastado', ordering='total_gastado')
    def gastado(self, usuario):
        total = usuario.total_gastado or 0
        return '$' + f'{total:,.0f}'.replace(',', '.')
