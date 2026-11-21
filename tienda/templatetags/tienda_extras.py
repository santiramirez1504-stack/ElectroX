"""
=====================================================================
 ElectroX - Filtros personalizados para plantillas (tienda_extras.py)
=====================================================================

Un "filtro" transforma un valor dentro de una plantilla HTML. Ejemplo:

    {% load tienda_extras %}
    {{ cancion.precio|pesos }}     ->   $3.500

Se usa para mostrar el dinero en formato colombiano: signo $, puntos
como separador de miles y sin decimales (los pesos no usan centavos).
"""
from decimal import Decimal, InvalidOperation

from django import template

# Registro donde Django busca los filtros de esta librería.
register = template.Library()


@register.filter
def pesos(valor):
    """Convierte 3500.00 en '$3.500'. Si el valor no es un número, lo deja igual."""
    try:
        numero = Decimal(valor)
    except (InvalidOperation, TypeError, ValueError):
        return valor
    # f'{3500:,.0f}' produce '3,500' (formato inglés) -> se cambia la coma por punto.
    return '$' + f'{numero:,.0f}'.replace(',', '.')


@register.filter
def estrellas(promedio):
    """
    Convierte un promedio (por ejemplo 3.6) en 5 estrellas: '★★★★☆'.
    round() redondea al entero más cercano. Sin reseñas (None) -> '☆☆☆☆☆'.
    """
    llenas = round(promedio) if promedio else 0
    return '★' * llenas + '☆' * (5 - llenas)


@register.simple_tag
def resumen_tienda():
    """
    Etiqueta para la portada del admin (templates/admin/index.html):

        {% resumen_tienda as resumen %}
        {{ resumen.ingresos|pesos }}

    simple_tag permite ejecutar una función de Python desde la plantilla y
    guardar el resultado en una variable con 'as'.
    """
    # Se importa aquí para que cargar la librería de filtros no dependa de los modelos.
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
