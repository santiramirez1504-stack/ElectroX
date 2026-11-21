"""
Funciones de apoyo que usan varias vistas (no son vistas: no reciben
peticiones directamente).
"""
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme

from ..models import Cancion, DetallePedido, Pedido


def estado_usuario(usuario):
    """
    Devuelve un diccionario con tres conjuntos de id de canciones del usuario:
        en_carrito  -> están en su carrito
        compradas   -> están en su biblioteca
        favoritos   -> las marcó con ♥

    Las plantillas los usan para cambiar los botones de cada tarjeta
    ("Agregar al carrito" / "En el carrito" / "Comprada", corazón lleno o vacío).
    Uso en una vista:  render(..., {'canciones': ..., **estado_usuario(request.user)})
    (los ** "desempacan" el diccionario dentro del otro).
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
    Redirige a la página de donde vino el usuario (campo oculto 'next' del
    formulario). Se valida que 'next' sea una dirección de ESTE sitio para
    evitar "open redirect" (que alguien redirija a una web maliciosa).
    """
    destino = request.POST.get('next') or request.GET.get('next')
    if destino and url_has_allowed_host_and_scheme(destino, allowed_hosts={request.get_host()}):
        return redirect(destino)
    return redirect(por_defecto, *args)
