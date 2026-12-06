"""
Filtros para las plantillas. Por ejemplo {{ cancion.precio|pesos }} muestra $3.500.
"""
from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def pesos(valor):
    """3500.00 -> $3.500"""
    try:
        numero = Decimal(valor)
    except (InvalidOperation, TypeError, ValueError):
        return valor
    # Python separa los miles con coma, la cambio por punto
    return '$' + f'{numero:,.0f}'.replace(',', '.')


@register.filter
def estrellas(promedio):
    """Pasa el promedio a estrellas, por ejemplo 3.6 -> ★★★★☆"""
    llenas = round(promedio) if promedio else 0
    return '★' * llenas + '☆' * (5 - llenas)


@register.simple_tag
def resumen_tienda():
    """Cifras para la página de inicio del admin (templates/admin/index.html)."""
    from django.contrib.auth.models import User
    from django.db.models import Sum

    from tienda.models import Cancion, Pedido

    pagados = Pedido.objects.filter(estado=Pedido.Estado.PAGADO)
    return {
        'ingresos': pagados.aggregate(total=Sum('total'))['total'] or 0,
        'pedidos_pagados': pagados.count(),
        'carritos_abiertos': Pedido.objects.filter(estado=Pedido.Estado.PENDIENTE, detalles__isnull=False).distinct().count(),
        'clientes': User.objects.filter(is_staff=False).count(),
        'canciones': Cancion.objects.disponibles().count(),
        'sin_audio': Cancion.objects.filter(archivo='').count(),
    }
