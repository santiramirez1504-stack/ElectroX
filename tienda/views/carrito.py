"""
=====================================================================
 Vistas del CARRITO: agregar, ver, quitar, vaciar, cupones y pagar
=====================================================================
El carrito es el pedido PENDIENTE del usuario (ver models.py).
Toda la lógica de negocio (validar, calcular totales, aplicar cupones,
pagar) está en el modelo Pedido; las vistas solo la llaman y muestran
mensajes. Así las reglas se cumplen igual desde la tienda y desde el admin.
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from ..forms import CuponForm
from ..models import Cancion, DetallePedido, Pedido
from .utilidades import volver


def _carrito_abierto(usuario):
    """Carrito (pedido PENDIENTE) del usuario, o None si no tiene."""
    return Pedido.objects.filter(usuario=usuario, estado=Pedido.Estado.PENDIENTE).first()


@login_required
@require_POST
def crear_pedido(request, cancion_id):
    """
    Agrega una canción al carrito del usuario (botón "Agregar al carrito").

    Pasos:
      1. Busca la canción (404 si no existe).
      2. Obtiene o crea el carrito (pedido PENDIENTE) del usuario.
      3. Crea la línea DetallePedido; el modelo valida las reglas
         (disponible, no repetida, no comprada antes).
      4. Recalcula el total y muestra un mensaje.
    """
    cancion = get_object_or_404(Cancion, id=cancion_id)
    carrito = Pedido.carrito_de(request.user)

    if carrito.detalles.filter(cancion=cancion).exists():
        # Mensaje amable en vez del error técnico de unique_together.
        messages.info(request, f'"{cancion.titulo}" ya está en tu carrito.')
        return volver(request, 'lista_canciones')

    try:
        DetallePedido.objects.create(pedido=carrito, cancion=cancion, precio_unitario=cancion.precio)
        carrito.recalcular_total()
        messages.success(request, f'"{cancion.titulo}" añadida a tu carrito.')
    except ValidationError as error:
        # error.messages es una lista con los textos de las reglas que fallaron.
        messages.error(request, ' '.join(error.messages))

    return volver(request, 'lista_canciones')


@login_required
def ver_carrito(request):
    """Canciones del carrito, subtotal, descuento del cupón y total."""
    carrito = _carrito_abierto(request.user)
    # select_related('cancion') trae la canción en la MISMA consulta (JOIN),
    # evitando una consulta extra por cada línea (problema "N+1").
    detalles = carrito.detalles.select_related('cancion') if carrito else []
    return render(request, 'tienda/carrito.html', {
        'carrito': carrito,
        'detalles': detalles,
        'formulario_cupon': CuponForm(),
    })


@login_required
@require_POST
def quitar_del_carrito(request, detalle_id):
    """Quita una canción del carrito. Solo puede tocar líneas de SU carrito pendiente."""
    detalle = get_object_or_404(
        DetallePedido,
        id=detalle_id,
        pedido__usuario=request.user,              # seguridad: no se tocan carritos ajenos
        pedido__estado=Pedido.Estado.PENDIENTE,    # no se modifican pedidos ya pagados
    )
    carrito = detalle.pedido
    titulo = detalle.cancion.titulo
    detalle.delete()
    carrito.recalcular_total()
    messages.success(request, f'"{titulo}" se quitó del carrito.')
    return redirect('ver_carrito')


@login_required
@require_POST
def vaciar_carrito(request):
    """Quita todas las canciones del carrito de una vez (y el cupón)."""
    carrito = _carrito_abierto(request.user)
    if carrito:
        carrito.detalles.all().delete()
        carrito.quitar_cupon()          # También recalcula el total
        messages.success(request, 'Tu carrito quedó vacío.')
    return redirect('ver_carrito')


@login_required
@require_POST
def aplicar_cupon(request):
    """Aplica el código de descuento que el cliente escribió en el carrito."""
    carrito = _carrito_abierto(request.user)
    formulario = CuponForm(request.POST)
    if carrito is None or not carrito.detalles.exists():
        messages.error(request, 'Agrega canciones al carrito antes de usar un cupón.')
    elif formulario.is_valid():
        try:
            cupon = carrito.aplicar_cupon(formulario.cleaned_data['codigo'])
            messages.success(request, f'Cupón {cupon.codigo} aplicado: {cupon.porcentaje}% de descuento.')
        except ValidationError as error:
            messages.error(request, ' '.join(error.messages))
    else:
        messages.error(request, 'Escribe un código de cupón.')
    return redirect('ver_carrito')


@login_required
@require_POST
def quitar_cupon(request):
    carrito = _carrito_abierto(request.user)
    if carrito and carrito.cupon:
        carrito.quitar_cupon()
        messages.info(request, 'Se quitó el cupón del carrito.')
    return redirect('ver_carrito')


@login_required
@require_POST
def pagar_carrito(request):
    """
    Confirma la compra del carrito (pago simulado).
    Si sale bien, las canciones pasan a la biblioteca del usuario.
    """
    carrito = _carrito_abierto(request.user)
    if carrito is None:
        messages.error(request, 'Tu carrito está vacío.')
        return redirect('ver_carrito')

    try:
        carrito.pagar()      # Toda la regla de negocio está en el modelo
    except ValidationError as error:
        messages.error(request, ' '.join(error.messages))
        return redirect('ver_carrito')

    messages.success(request, f'¡Pago exitoso! Pedido #{carrito.id} confirmado. Tus canciones ya están en tu biblioteca.')
    return redirect('ver_pedido', pedido_id=carrito.id)
