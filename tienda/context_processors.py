"""
Esta función corre en todas las páginas y manda a las plantillas cuántas
canciones hay en el carrito y en favoritos (los números del menú).
Está registrada en settings.py, en TEMPLATES.
"""
from .models import DetallePedido, Pedido


def carrito(request):
    """Agrega cantidad_carrito y cantidad_favoritos a todas las plantillas."""
    # Si no ha iniciado sesión no tiene nada
    if not request.user.is_authenticated:
        return {'cantidad_carrito': 0, 'cantidad_favoritos': 0}

    return {
        # Canciones del pedido pendiente (el carrito)
        'cantidad_carrito': DetallePedido.objects.filter(
            pedido__usuario=request.user,
            pedido__estado=Pedido.Estado.PENDIENTE,
        ).count(),
        'cantidad_favoritos': request.user.favoritos.count(),
    }
