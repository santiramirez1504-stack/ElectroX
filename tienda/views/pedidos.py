"""Vistas de pedidos: historial, detalle y factura."""
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import get_object_or_404, render

from ..models import Pedido


@login_required
def mis_pedidos(request):
    """Historial de pedidos (sin el carrito)."""
    pedidos = (
        Pedido.objects.filter(usuario=request.user)
        .exclude(estado=Pedido.Estado.PENDIENTE)
        .annotate(num_canciones=Count('detalles'))
    )
    return render(request, 'tienda/mis_pedidos.html', {'pedidos': pedidos})


@login_required
def ver_pedido(request, pedido_id):
    """
    Detalle de un pedido. Filtro también por usuario para que nadie vea
    pedidos de otro cambiando el número en la URL (sale 404, CP-014).
    """
    pedido = get_object_or_404(Pedido, id=pedido_id, usuario=request.user)
    detalles = pedido.detalles.select_related('cancion')
    return render(request, 'tienda/detalle_pedido.html', {'pedido': pedido, 'detalles': detalles})


@login_required
def factura(request, pedido_id):
    """
    Factura de un pedido pagado. Es una página sin menú para imprimirla o
    guardarla en PDF desde el navegador. El admin puede ver todas.
    """
    filtros = {'id': pedido_id, 'estado': Pedido.Estado.PAGADO}
    if not request.user.is_staff:
        filtros['usuario'] = request.user
    pedido = get_object_or_404(Pedido.objects.select_related('usuario', 'cupon'), **filtros)
    return render(request, 'tienda/factura.html', {
        'pedido': pedido,
        'detalles': pedido.detalles.select_related('cancion'),
    })
