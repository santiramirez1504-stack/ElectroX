"""
=====================================================================
 Vistas de RESEÑAS: calificar y comentar canciones compradas
=====================================================================
"""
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
    Crea la reseña del usuario o, si ya tenía una, la actualiza.

    Se le pasa al formulario una reseña con usuario y canción ya asignados
    (instance=...), para que la validación del modelo (Resena.clean) pueda
    revisar que el usuario sí compró la canción.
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
        # Junta todos los errores (de campos y generales) en un solo mensaje.
        errores = [e for lista in formulario.errors.values() for e in lista]
        messages.error(request, ' '.join(errores))
    # '#resenas' hace que el navegador baje directo a la sección de reseñas.
    return redirect(f'/cancion/{cancion.id}/#resenas')


@login_required
@require_POST
def eliminar_resena(request, cancion_id):
    """Borra la reseña propia de una canción."""
    Resena.objects.filter(usuario=request.user, cancion_id=cancion_id).delete()
    messages.info(request, 'Tu reseña se eliminó.')
    return redirect('detalle_cancion', cancion_id=cancion_id)
