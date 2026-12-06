"""Vistas de reseñas: calificar y comentar canciones compradas."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from ..forms import ResenaForm
from ..models import Cancion, Resena


@login_required
@require_POST
def guardar_resena(request, cancion_id):
    """
    Crea la reseña o la actualiza si ya tenía una. Le paso al formulario la
    reseña con usuario y canción para que Resena.clean revise que la compró.
    """
    cancion = get_object_or_404(Cancion, id=cancion_id)
    resena = Resena.objects.filter(usuario=request.user, cancion=cancion).first()
    nueva = resena is None
    if nueva:
        resena = Resena(usuario=request.user, cancion=cancion)

    formulario = ResenaForm(request.POST, instance=resena)
    if formulario.is_valid():
        formulario.save()
        messages.success(request, '¡Gracias por tu reseña!' if nueva else 'Tu reseña se actualizó.')
    else:
        # Junto todos los errores en un solo mensaje
        errores = [e for lista in formulario.errors.values() for e in lista]
        messages.error(request, ' '.join(errores))
    # #resenas baja directo a la parte de reseñas
    return redirect(f'/cancion/{cancion.id}/#resenas')


@login_required
@require_POST
def eliminar_resena(request, cancion_id):
    """Borra la reseña propia de una canción."""
    Resena.objects.filter(usuario=request.user, cancion_id=cancion_id).delete()
    messages.info(request, 'Tu reseña se eliminó.')
    return redirect('detalle_cancion', cancion_id=cancion_id)
