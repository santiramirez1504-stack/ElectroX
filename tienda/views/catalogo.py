"""Vistas del catálogo. Son públicas, no piden iniciar sesión."""
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, render

from ..forms import ResenaForm
from ..models import Cancion, Resena
from .utilidades import estado_usuario

# Formas de ordenar el catálogo: valor en la URL -> (texto, campos)
# nulls_last deja de últimas las canciones sin reseñas
ORDENES = {
    'artista': ('Artista (A-Z)', ['artista', 'titulo']),
    'nuevas': ('Más nuevas', ['-fecha_lanzamiento', 'titulo']),
    'vendidas': ('Más vendidas', ['-num_ventas', 'titulo']),
    'calificadas': ('Mejor calificadas', [F('promedio').desc(nulls_last=True), '-num_resenas', 'titulo']),
    'precio_asc': ('Precio: menor a mayor', ['precio', 'titulo']),
    'precio_desc': ('Precio: mayor a menor', ['-precio', 'titulo']),
}


def _decimal_o_none(texto):
    """Pasa el precio del filtro a número, o None si no sirve."""
    try:
        return Decimal(texto) if texto else None
    except InvalidOperation:
        return None


# HOME
def inicio(request):
    """Página de inicio: canción destacada, destacadas, techno, novedades y géneros."""
    canciones = Cancion.objects.disponibles().con_estadisticas()
    destacadas = list(canciones.filter(destacada=True).order_by('-fecha_lanzamiento')[:7])
    return render(request, 'tienda/inicio.html', {
        'spotlight': destacadas[0] if destacadas else None,
        'destacadas': destacadas[1:],
        'techno': canciones.filter(genero='Techno').order_by('-fecha_lanzamiento')[:8],
        'novedades': canciones.order_by('-fecha_lanzamiento')[:8],
        'generos': Cancion.objects.disponibles().values('genero').annotate(total=Count('id')).order_by('genero'),
        **estado_usuario(request.user),
    })


# EXPLORAR MÚSICA
def explorar(request):
    """Géneros, más vendidas, mejor calificadas y novedades."""
    canciones = Cancion.objects.disponibles().con_estadisticas()
    return render(request, 'tienda/explorar.html', {
        'generos': Cancion.objects.disponibles().values('genero').annotate(total=Count('id')).order_by('genero'),
        'mas_vendidas': canciones.filter(num_ventas__gt=0).order_by('-num_ventas', 'titulo')[:8],
        'mejor_calificadas': canciones.filter(num_resenas__gt=0).order_by('-promedio', '-num_resenas')[:8],
        'novedades': canciones.order_by('-fecha_lanzamiento')[:8],
        **estado_usuario(request.user),
    })


# CATÁLOGO
def lista_canciones(request):
    """
    Catálogo con búsqueda (q), filtro por género y precio, orden y páginas.
    """
    # Orden
    orden = request.GET.get('orden', 'artista')
    if orden not in ORDENES:
        orden = 'artista'

    # Calcular estrellas y ventas de todas las canciones hacía el catálogo muy
    # lento (CP-020). Solo lo hago con todas si el orden lo necesita, si no lo
    # hago después solo para las 12 de la página.
    necesita_estadisticas = orden in ('vendidas', 'calificadas')
    canciones = Cancion.objects.disponibles()
    if necesita_estadisticas:
        canciones = canciones.con_estadisticas()

    # Búsqueda
    q = request.GET.get('q', '').strip()
    if q:
        # Busca en título, artista o álbum sin importar mayúsculas
        canciones = canciones.filter(Q(titulo__icontains=q) | Q(artista__icontains=q) | Q(album__icontains=q))

    # Género
    genero = request.GET.get('genero', '').strip()
    if genero:
        canciones = canciones.filter(genero=genero)

    # Precio (gte es >= y lte es <=)
    precio_min = _decimal_o_none(request.GET.get('precio_min', '').strip())
    precio_max = _decimal_o_none(request.GET.get('precio_max', '').strip())
    if precio_min is not None:
        canciones = canciones.filter(precio__gte=precio_min)
    if precio_max is not None:
        canciones = canciones.filter(precio__lte=precio_max)

    canciones = canciones.order_by(*ORDENES[orden][1])

    # Paginación de a 12 (parte de la corrección de la NC-002)
    paginador = Paginator(canciones, settings.CANCIONES_POR_PAGINA)
    # get_page no falla si mandan una página que no existe
    pagina = paginador.get_page(request.GET.get('page'))

    if not necesita_estadisticas:
        # Estadísticas solo de las canciones de esta página
        ids = [cancion.id for cancion in pagina]
        con_datos = Cancion.objects.filter(id__in=ids).con_estadisticas().in_bulk()
        # Las pongo en el mismo orden
        pagina.object_list = [con_datos[i] for i in ids]

    # Para que al cambiar de página no se pierdan los filtros
    parametros = request.GET.copy()
    parametros.pop('page', None)

    return render(request, 'tienda/lista_canciones.html', {
        'canciones': pagina,
        'pagina': pagina,
        'total_resultados': paginador.count,
        'q': q,
        'genero': genero,
        'precio_min': request.GET.get('precio_min', ''),
        'precio_max': request.GET.get('precio_max', ''),
        'orden': orden,
        'ordenes': [(clave, texto) for clave, (texto, _) in ORDENES.items()],
        'generos': Cancion.objects.disponibles().order_by('genero').values_list('genero', flat=True).distinct(),
        'filtros_activos': bool(q or genero or precio_min is not None or precio_max is not None),
        'parametros': parametros.urlencode(),
        **estado_usuario(request.user),
    })


# FICHA DE LA CANCIÓN
def detalle_cancion(request, cancion_id):
    """
    Ficha de la canción con sus reseñas. Si la retiraron de la venta solo
    la ve quien ya la compró.
    """
    cancion = get_object_or_404(Cancion.objects.con_estadisticas(), id=cancion_id)
    estado = estado_usuario(request.user)

    if not cancion.disponible and cancion.id not in estado['compradas']:
        raise Http404('Canción no disponible')

    # Si ya tiene reseña la cargo en el formulario para editarla
    mi_resena = None
    formulario_resena = None
    if cancion.id in estado['compradas']:
        mi_resena = Resena.objects.filter(usuario=request.user, cancion=cancion).first()
        formulario_resena = ResenaForm(instance=mi_resena)

    relacionadas = (
        Cancion.objects.disponibles().con_estadisticas()
        .filter(Q(artista=cancion.artista) | Q(genero=cancion.genero))
        .exclude(id=cancion.id)
        .order_by('-fecha_lanzamiento')[:4]
    )
    return render(request, 'tienda/detalle_cancion.html', {
        'cancion': cancion,
        'resenas': cancion.resenas.select_related('usuario'),
        'mi_resena': mi_resena,
        'formulario_resena': formulario_resena,
        'relacionadas': relacionadas,
        **estado,
    })


# PÁGINA DE ARTISTA
def artista(request, nombre):
    """Canciones de un artista."""
    canciones = (
        Cancion.objects.disponibles().con_estadisticas()
        .filter(artista__iexact=nombre).order_by('-fecha_lanzamiento')
    )
    if not canciones:
        raise Http404('Artista no encontrado')
    return render(request, 'tienda/artista.html', {
        'nombre': canciones[0].artista,     # con las mayúsculas bien
        'canciones': canciones,
        'generos': sorted({c.genero for c in canciones}),
        'portada': next((c.url_portada for c in canciones if c.url_portada), ''),
        **estado_usuario(request.user),
    })


# AYUDA
def ayuda(request):
    """Preguntas frecuentes."""
    return render(request, 'tienda/ayuda.html')
