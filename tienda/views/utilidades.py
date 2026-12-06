"""Funciones que uso en varias vistas."""
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme

from ..models import Cancion, DetallePedido, Pedido


def estado_usuario(usuario):
    """
    Devuelve los id de las canciones que el usuario tiene en el carrito,
    las que compró y sus favoritas. Con esto las plantillas saben qué botón
    mostrar en cada tarjeta.
    """
    if not usuario.is_authenticated:
        return {'en_carrito': set(), 'compradas': set(), 'favoritos': set()}
    return {
        'en_carrito': set(
            DetallePedido.objects.filter(
                pedido__usuario=usuario, pedido__estado=Pedido.Estado.PENDIENTE
            ).values_list('cancion_id', flat=True)
        ),
        'compradas': set(Cancion.objects.compradas_por(usuario).values_list('id', flat=True)),
        'favoritos': set(usuario.favoritos.values_list('cancion_id', flat=True)),
    }


def volver(request, por_defecto, *args):
    """
    Regresa a la página de donde venía el usuario (campo next). Reviso que
    next sea de este mismo sitio para que no lo manden a otra página.
    """
    destino = request.POST.get('next') or request.GET.get('next')
    if destino and url_has_allowed_host_and_scheme(destino, allowed_hosts={request.get_host()}):
        return redirect(destino)
    return redirect(por_defecto, *args)
