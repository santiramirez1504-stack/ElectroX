"""
=====================================================================
 Vistas del CATÁLOGO: inicio, explorar, catálogo, ficha, artista, ayuda
=====================================================================
Todas son públicas: no necesitan iniciar sesión.
"""
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, render

from ..forms import ResenaForm
from ..models import Cancion, Resena
from .utilidades import estado_usuario

# Opciones de orden del catálogo: valor en la URL -> (texto, campos de order_by)
# F('promedio').desc(nulls_last=True) pone al final las canciones sin reseñas.
ORDENES = {
    'artista': ('Artista (A-Z)', ['artista', 'titulo']),
    'nuevas': ('Más nuevas', ['-fecha_lanzamiento', 'titulo']),
    'vendidas': ('Más vendidas', ['-num_ventas', 'titulo']),
    'calificadas': ('Mejor calificadas', [F('promedio').desc(nulls_last=True), '-num_resenas', 'titulo']),
    'precio_asc': ('Precio: menor a mayor', ['precio', 'titulo']),
    'precio_desc': ('Precio: mayor a menor', ['-precio', 'titulo']),
}


def _decimal_o_none(texto):
    """Convierte el texto de un filtro de precio en número; si no es válido devuelve None."""
    try:
        return Decimal(texto) if texto else None
    except InvalidOperation:
        return None


# ---------------------------------------------------------------------
# HOME
# ---------------------------------------------------------------------
def inicio(request):
    """
    Página principal:
      - Banner con una canción destacada (spotlight).
      - Fila de canciones destacadas, lo nuevo en Techno y novedades.
      - Géneros para explorar.
    """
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


# ---------------------------------------------------------------------
# EXPLORAR MÚSICA
# ---------------------------------------------------------------------
def explorar(request):
    """
    Recomendaciones para descubrir música:
      - Géneros con su cantidad de canciones (enlazan al catálogo filtrado).
      - Más vendidas (ventas en pedidos PAGADOS).
      - Mejor calificadas (promedio de reseñas).
      - Novedades (lanzamientos más recientes).
    """
    canciones = Cancion.objects.disponibles().con_estadisticas()
    return render(request, 'tienda/explorar.html', {
        'generos': Cancion.objects.disponibles().values('genero').annotate(total=Count('id')).order_by('genero'),
        'mas_vendidas': canciones.filter(num_ventas__gt=0).order_by('-num_ventas', 'titulo')[:8],
        'mejor_calificadas': canciones.filter(num_resenas__gt=0).order_by('-promedio', '-num_resenas')[:8],
        'novedades': canciones.order_by('-fecha_lanzamiento')[:8],
        **estado_usuario(request.user),
    })


# ---------------------------------------------------------------------
# CATÁLOGO (búsqueda + filtros + orden + paginación)
# ---------------------------------------------------------------------
def lista_canciones(request):
    """
    Catálogo de canciones disponibles.

    Parámetros opcionales en la URL (los envía el formulario de filtros):
        ?q=avicii              busca en título, artista o álbum
        ?genero=Techno         filtra por género
        ?precio_min=3000       precio mínimo
        ?precio_max=4500       precio máximo
        ?orden=precio_asc      orden (ver ORDENES)
        ?page=2                número de página
    """
    # --- Orden ---
    orden = request.GET.get('orden', 'artista')
    if orden not in ORDENES:
        orden = 'artista'

    # Rendimiento (CP-020): calcular estrellas y ventas exige unir tablas y
    # agrupar. Hacerlo sobre TODAS las canciones en cada visita hacía el
    # catálogo 20 veces más lento. Por eso solo se calculan para todas
    # cuando el orden lo necesita; en los demás casos se calculan después,
    # únicamente para las 12 canciones de la página (ver más abajo).
    necesita_estadisticas = orden in ('vendidas', 'calificadas')
    canciones = Cancion.objects.disponibles()
    if necesita_estadisticas:
        canciones = canciones.con_estadisticas()

    # --- Búsqueda por texto ---
    q = request.GET.get('q', '').strip()
    if q:
        # Q() permite combinar condiciones con | (OR).
        # icontains = "contiene", sin importar mayúsculas (LIKE '%texto%' en SQL).
        canciones = canciones.filter(Q(titulo__icontains=q) | Q(artista__icontains=q) | Q(album__icontains=q))

    # --- Filtro por género ---
    genero = request.GET.get('genero', '').strip()
    if genero:
        canciones = canciones.filter(genero=genero)

    # --- Rango de precio ---
    # gte = "mayor o igual que" (>=), lte = "menor o igual que" (<=)
    precio_min = _decimal_o_none(request.GET.get('precio_min', '').strip())
    precio_max = _decimal_o_none(request.GET.get('precio_max', '').strip())
    if precio_min is not None:
        canciones = canciones.filter(precio__gte=precio_min)
    if precio_max is not None:
        canciones = canciones.filter(precio__lte=precio_max)

    canciones = canciones.order_by(*ORDENES[orden][1])

    # --- Paginación (corrige NC-002): se envían de a 12 canciones por página ---
    paginador = Paginator(canciones, settings.CANCIONES_POR_PAGINA)
    # get_page() tolera valores raros (?page=abc o ?page=999) sin dar error.
    pagina = paginador.get_page(request.GET.get('page'))

    if not necesita_estadisticas:
        # Estadísticas solo de las canciones de esta página (una consulta pequeña).
        ids = [cancion.id for cancion in pagina]
        con_datos = Cancion.objects.filter(id__in=ids).con_estadisticas().in_bulk()   # {id: canción}
        # Se reemplaza la lista de la página conservando el mismo orden.
        pagina.object_list = [con_datos[i] for i in ids]

    # Parámetros actuales sin 'page', para que los enlaces de paginación
    # conserven la búsqueda, los filtros y el orden.
    parametros = request.GET.copy()
    parametros.pop('page', None)

    return render(request, 'tienda/lista_canciones.html', {
        'canciones': pagina,          # La página actual (se puede recorrer con for)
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


# ---------------------------------------------------------------------
# FICHA DE CANCIÓN (con reseñas)
# ---------------------------------------------------------------------
def detalle_cancion(request, cancion_id):
    """
    Ficha de una canción: portada, datos, muestra de audio, calificación,
    reseñas, formulario para reseñar (solo si la compró) y relacionadas.
    Una canción retirada de la venta solo la puede ver quien ya la compró.
    """
    cancion = get_object_or_404(Cancion.objects.con_estadisticas(), id=cancion_id)
    estado = estado_usuario(request.user)

    if not cancion.disponible and cancion.id not in estado['compradas']:
        raise Http404('Canción no disponible')

    # Reseña propia (si existe) para precargar el formulario y poder editarla.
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


# ---------------------------------------------------------------------
# PÁGINA DE ARTISTA
# ---------------------------------------------------------------------
def artista(request, nombre):
    """
    Todas las canciones disponibles de un artista, con sus géneros y la
    portada de su canción más reciente como imagen de cabecera.
    """
    canciones = (
        Cancion.objects.disponibles().con_estadisticas()
        .filter(artista__iexact=nombre).order_by('-fecha_lanzamiento')
    )
    if not canciones:
        raise Http404('Artista no encontrado')
    return render(request, 'tienda/artista.html', {
        'nombre': canciones[0].artista,     # Nombre con las mayúsculas originales
        'canciones': canciones,
        'generos': sorted({c.genero for c in canciones}),
        'portada': next((c.url_portada for c in canciones if c.url_portada), ''),
        **estado_usuario(request.user),
    })


# ---------------------------------------------------------------------
# AYUDA (preguntas frecuentes)
# ---------------------------------------------------------------------
def ayuda(request):
    """Página estática de preguntas frecuentes y contacto."""
    return render(request, 'tienda/ayuda.html')
