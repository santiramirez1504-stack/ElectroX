"""
=====================================================================
 ElectroX - Procesadores de contexto (context_processors.py)
=====================================================================

Un "context processor" es una función que Django ejecuta en CADA
página y cuyo resultado (un diccionario) queda disponible en TODAS las
plantillas. Está registrado en settings.py -> TEMPLATES -> OPTIONS.

Lo usamos para mostrar en el menú superior cuántas canciones hay en el
carrito y en favoritos (los numeritos de los íconos) sin tener que
calcularlo en cada vista por separado.
"""
from .models import DetallePedido, Pedido


def carrito(request):
    """Agrega {{ cantidad_carrito }} y {{ cantidad_favoritos }} a todas las plantillas."""
    # Un visitante sin sesión no tiene carrito ni favoritos.
    if not request.user.is_authenticated:
        return {'cantidad_carrito': 0, 'cantidad_favoritos': 0}

    return {
        # Cuenta las líneas del pedido PENDIENTE del usuario (una consulta).
        'cantidad_carrito': DetallePedido.objects.filter(
            pedido__usuario=request.user,
            pedido__estado=Pedido.Estado.PENDIENTE,
        ).count(),
        'cantidad_favoritos': request.user.favoritos.count(),
    }
