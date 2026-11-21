"""
=====================================================================
 Vistas de MI MÚSICA: biblioteca, escuchar/descargar, playlists, favoritos
=====================================================================
Todas exigen iniciar sesión. Cada consulta filtra por request.user, así
nadie puede ver ni modificar la música, playlists o favoritos de otro.
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from ..forms import PlaylistForm
from ..models import Cancion, Favorito, Playlist
from .utilidades import estado_usuario, volver


# ---------------------------------------------------------------------
# BIBLIOTECA
# ---------------------------------------------------------------------
@login_required
def biblioteca(request):
    """Canciones que el usuario ya pagó, con reproductor, descarga y opción de agregarlas a una playlist."""
    canciones = Cancion.objects.compradas_por(request.user).order_by('artista', 'titulo')
    return render(request, 'tienda/biblioteca.html', {
        'canciones': canciones,
        'playlists': request.user.playlists.all(),
    })


@login_required
def archivo_cancion(request, cancion_id, descargar=False):
    """
    Entrega el archivo COMPLETO de una canción (streaming o descarga).

    Seguridad: el archivo está en una carpeta privada sin dirección web.
    La única forma de obtenerlo es esta vista, que primero verifica que
    el usuario haya comprado la canción. Si no, responde 404 (no se
    revela si el archivo existe).

    - /biblioteca/escuchar/5/   -> descargar=False: el navegador lo reproduce
    - /biblioteca/descargar/5/  -> descargar=True:  el navegador lo guarda
    """
    cancion = get_object_or_404(Cancion.objects.compradas_por(request.user), id=cancion_id)
    if not cancion.archivo:
        raise Http404('Esta canción todavía no tiene archivo de audio.')

    extension = cancion.archivo.name.rsplit('.', 1)[-1]
    # FileResponse envía el archivo por partes (no lo carga todo en memoria).
    # as_attachment=True agrega la cabecera que fuerza la descarga.
    return FileResponse(
        cancion.archivo.open('rb'),
        as_attachment=descargar,
        filename=f'{cancion.artista} - {cancion.titulo}.{extension}',
    )


# ---------------------------------------------------------------------
# PLAYLISTS
# ---------------------------------------------------------------------
@login_required
def mis_playlists(request):
    """
    Lista las playlists del usuario y permite crear una nueva.
    GET  -> muestra la lista y el formulario vacío.
    POST -> crea la playlist (si el formulario es válido).
    """
    if request.method == 'POST':
        formulario = PlaylistForm(request.POST, usuario=request.user)
        if formulario.is_valid():
            # commit=False crea el objeto sin guardarlo, para asignarle el usuario antes.
            playlist = formulario.save(commit=False)
            playlist.usuario = request.user
            playlist.save()
            messages.success(request, f'Playlist "{playlist.nombre}" creada.')
            return redirect('ver_playlist', playlist_id=playlist.id)
    else:
        formulario = PlaylistForm(usuario=request.user)

    playlists = request.user.playlists.annotate(num_canciones=Count('canciones'))
    return render(request, 'tienda/playlists.html', {'playlists': playlists, 'formulario': formulario})


@login_required
def ver_playlist(request, playlist_id):
    """Canciones de una playlist (con reproductor) y canciones de la biblioteca que se pueden agregar."""
    # Filtrar por usuario: nadie puede ver las playlists de otra persona.
    playlist = get_object_or_404(Playlist, id=playlist_id, usuario=request.user)
    canciones = playlist.canciones.order_by('artista', 'titulo')
    disponibles_para_agregar = (
        Cancion.objects.compradas_por(request.user)
        .exclude(id__in=canciones.values('id'))
        .order_by('artista', 'titulo')
    )
    return render(request, 'tienda/detalle_playlist.html', {
        'playlist': playlist,
        'canciones': canciones,
        'disponibles_para_agregar': disponibles_para_agregar,
    })


@login_required
@require_POST
def agregar_a_playlist(request):
    """
    Agrega una canción a una playlist. Recibe por POST:
        playlist_id  y  cancion_id
    Solo se pueden agregar canciones COMPRADAS a playlists PROPIAS.
    """
    playlist = get_object_or_404(Playlist, id=request.POST.get('playlist_id'), usuario=request.user)
    cancion = Cancion.objects.compradas_por(request.user).filter(id=request.POST.get('cancion_id')).first()

    if cancion is None:
        messages.error(request, 'Solo puedes agregar canciones que ya compraste.')
    elif playlist.canciones.filter(id=cancion.id).exists():
        messages.info(request, f'"{cancion.titulo}" ya está en "{playlist.nombre}".')
    else:
        playlist.canciones.add(cancion)   # Inserta una fila en la tabla intermedia
        messages.success(request, f'"{cancion.titulo}" agregada a "{playlist.nombre}".')

    # Vuelve a la página desde donde se agregó (biblioteca o la playlist).
    return volver(request, 'mis_playlists')


@login_required
@require_POST
def quitar_de_playlist(request, playlist_id, cancion_id):
    """Quita una canción de la playlist (la canción sigue en la biblioteca)."""
    playlist = get_object_or_404(Playlist, id=playlist_id, usuario=request.user)
    playlist.canciones.remove(cancion_id)  # Borra la fila de la tabla intermedia
    messages.success(request, 'Canción quitada de la playlist.')
    return redirect('ver_playlist', playlist_id=playlist.id)


@login_required
@require_POST
def eliminar_playlist(request, playlist_id):
    """Borra la playlist completa (las canciones siguen en la biblioteca)."""
    playlist = get_object_or_404(Playlist, id=playlist_id, usuario=request.user)
    nombre = playlist.nombre
    playlist.delete()
    messages.success(request, f'Playlist "{nombre}" eliminada.')
    return redirect('mis_playlists')


# ---------------------------------------------------------------------
# FAVORITOS (lista de deseos)
# ---------------------------------------------------------------------
@login_required
def mis_favoritos(request):
    """Canciones que el usuario marcó con ♥ (en el orden en que las marcó)."""
    canciones = (
        Cancion.objects.con_estadisticas()
        .filter(favoritos__usuario=request.user)
        .order_by('-favoritos__fecha')
    )
    return render(request, 'tienda/favoritos.html', {'canciones': canciones, **estado_usuario(request.user)})


@login_required
@require_POST
def alternar_favorito(request, cancion_id):
    """
    Botón ♥: si la canción no estaba en favoritos la agrega; si ya estaba, la quita.
    get_or_create devuelve (objeto, creado): creado=False significa que ya existía.
    """
    cancion = get_object_or_404(Cancion, id=cancion_id)
    favorito, creado = Favorito.objects.get_or_create(usuario=request.user, cancion=cancion)
    if creado:
        messages.success(request, f'"{cancion.titulo}" se agregó a tus favoritos.')
    else:
        favorito.delete()
        messages.info(request, f'"{cancion.titulo}" se quitó de tus favoritos.')
    return volver(request, 'mis_favoritos')
