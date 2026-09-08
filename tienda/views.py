from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.contrib import messages
from .models import Cancion, Pedido, DetallePedido


def lista_canciones(request):
    canciones = Cancion.objects.filter(disponible=True).order_by('artista', 'titulo')
    return render(request, 'tienda/lista_canciones.html', {'canciones': canciones})


@login_required
def crear_pedido(request, cancion_id):
    cancion = get_object_or_404(Cancion, id=cancion_id)

    pedido, creado = Pedido.objects.get_or_create(
        usuario=request.user,
        estado=Pedido.Estado.PENDIENTE,
    )

    try:
        DetallePedido.objects.create(
            pedido=pedido,
            cancion=cancion,
            precio_unitario=cancion.precio,
        )
        pedido.recalcular_total()
        messages.success(request, f'"{cancion.titulo}" añadida a tu pedido.')
    except ValidationError as e:
        messages.error(request, str(e))

    return redirect('lista_canciones')


@login_required
def ver_pedido(request, pedido_id):
    pedido = get_object_or_404(Pedido, id=pedido_id, usuario=request.user)
    return render(request, 'tienda/detalle_pedido.html', {'pedido': pedido})