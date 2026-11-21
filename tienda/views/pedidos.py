"""
=====================================================================
 Vistas de PEDIDOS: historial, detalle y factura
=====================================================================
"""
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import get_object_or_404, render

from ..models import Pedido


@login_required
def mis_pedidos(request):
    """Historial de pedidos del usuario (pagados y cancelados; el carrito no)."""
    pedidos = (
        Pedido.objects.filter(usuario=request.user)
        .exclude(estado=Pedido.Estado.PENDIENTE)
        .annotate(num_canciones=Count('detalles'))
    )
    return render(request, 'tienda/mis_pedidos.html', {'pedidos': pedidos})


@login_required
def ver_pedido(request, pedido_id):
    """
    Detalle de un pedido.

    Se filtra por id Y por usuario: si alguien cambia el número en la URL
    para ver el pedido de otra persona, recibe 404 (prueba CP-014 a).
    """
    pedido = get_object_or_404(Pedido, id=pedido_id, usuario=request.user)
    detalles = pedido.detalles.select_related('cancion')
    return render(request, 'tienda/detalle_pedido.html', {'pedido': pedido, 'detalles': detalles})


@login_required
def factura(request, pedido_id):
    """
    Comprobante de compra imprimible. Solo existe para pedidos PAGADOS.

    Es una página aparte (sin el menú de la tienda) pensada para imprimir:
    el botón "Imprimir / Guardar PDF" abre el diálogo de impresión del
    navegador, donde se puede elegir "Guardar como PDF". Así no se necesita
    ninguna librería extra para generar PDF.

    El administrador (is_staff) puede ver la factura de cualquier pedido.
    """
    filtros = {'id': pedido_id, 'estado': Pedido.Estado.PAGADO}
    if not request.user.is_staff:
        filtros['usuario'] = request.user
    pedido = get_object_or_404(Pedido.objects.select_related('usuario', 'cupon'), **filtros)
    return render(request, 'tienda/factura.html', {
        'pedido': pedido,
        'detalles': pedido.detalles.select_related('cancion'),
    })
