"""
=====================================================================
 ElectroX - Panel de administración (tienda/admin.py)
=====================================================================

El admin de Django (/admin/) es la herramienta del actor ADMINISTRADOR.
Solo pueden entrar usuarios con is_staff=True (se crean con
`py manage.py createsuperuser` o con el comando cargar_datos_demo).

Con @admin.register(Modelo) se registra cada modelo y con la clase
ModelAdmin se configura cómo se ve y cómo se comporta:
    list_display     columnas de la lista
    list_filter      filtros de la barra lateral
    search_fields    campos donde busca la caja de búsqueda
    list_editable    columnas que se pueden editar desde la lista
    readonly_fields  campos que se muestran pero no se pueden cambiar
    inlines          modelos "hijos" que se editan dentro del padre
    actions          acciones masivas sobre varios registros seleccionados

El diseño (colores de ElectroX) está en templates/admin/ y en
static/css/admin_electrox.css.
"""
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.utils.html import format_html

from .models import Cancion, Cupon, DetallePedido, Favorito, Pedido, Playlist, Resena


# =====================================================================
# CANCIONES
# =====================================================================
@admin.register(Cancion)
class CancionAdmin(admin.ModelAdmin):
    """Gestión del catálogo: crear, editar, retirar y eliminar canciones."""

    list_display = ('miniatura', 'titulo', 'artista', 'album', 'genero', 'precio',
                    'num_ventas', 'tiene_audio', 'destacada', 'disponible')
    list_display_links = ('miniatura', 'titulo')   # Columnas que abren el formulario
    list_filter = ('disponible', 'destacada', 'genero')
    search_fields = ('titulo', 'artista', 'album')
    list_editable = ('precio', 'destacada', 'disponible')     # Cambiar precio o retirar sin abrir el formulario
    list_per_page = 25
    actions = ['retirar_de_la_venta', 'poner_a_la_venta']

    # fieldsets agrupa los campos del formulario en secciones con título.
    fieldsets = (
        ('Datos de la canción', {'fields': ('titulo', 'artista', 'album', 'genero', 'duracion', 'fecha_lanzamiento')}),
        ('Venta', {'fields': ('precio', 'disponible', 'destacada')}),
        ('Archivos', {
            'fields': ('portada', 'portada_url', 'vista_portada', 'muestra', 'muestra_url', 'archivo'),
            'description': 'La portada y la muestra son públicas: se pueden subir como archivo o indicar '
                           'una URL externa (por ejemplo la muestra oficial de iTunes). La canción completa '
                           'es privada: solo la reciben los clientes que la compran.',
        }),
    )
    readonly_fields = ('vista_portada',)

    def get_queryset(self, request):
        # annotate agrega el número de ventas pagadas a cada canción en la
        # MISMA consulta, para mostrarlo en la columna "Ventas" y poder ordenar.
        return super().get_queryset(request).annotate(
            ventas_pagadas=Count('ventas', filter=Q(ventas__pedido__estado=Pedido.Estado.PAGADO))
        ).order_by('artista', 'titulo')   # Orden fijo: la paginación del admin lo necesita

    @admin.display(description='Ventas', ordering='ventas_pagadas')
    def num_ventas(self, cancion):
        return cancion.ventas_pagadas

    @admin.display(description='Portada')
    def miniatura(self, cancion):
        """Imagen pequeña en la lista; si no hay portada, un recuadro con la inicial."""
        if cancion.url_portada:
            # format_html escapa los valores: evita inyectar HTML con el nombre del archivo.
            return format_html('<img src="{}" class="ex-miniatura" alt="">', cancion.url_portada)
        return format_html('<span class="ex-miniatura ex-sin-portada">{}</span>', cancion.titulo[:1].upper())

    @admin.display(description='Vista previa')
    def vista_portada(self, cancion):
        if cancion.url_portada:
            return format_html('<img src="{}" class="ex-portada-grande" alt="">', cancion.url_portada)
        return 'Sin portada (en la tienda se muestra un degradado de color).'

    @admin.display(description='Audio', boolean=True)
    def tiene_audio(self, cancion):
        """Ícono verde/rojo en la lista: ¿la canción tiene algún audio (completo o muestra)?"""
        return bool(cancion.archivo or cancion.url_muestra)

    @admin.action(description='Retirar de la venta las canciones seleccionadas')
    def retirar_de_la_venta(self, request, queryset):
        # update() cambia todas las filas seleccionadas en una sola consulta SQL.
        cantidad = queryset.update(disponible=False)
        self.message_user(request, f'{cantidad} canción(es) retirada(s) de la venta.', messages.SUCCESS)

    @admin.action(description='Poner a la venta las canciones seleccionadas')
    def poner_a_la_venta(self, request, queryset):
        cantidad = queryset.update(disponible=True)
        self.message_user(request, f'{cantidad} canción(es) puesta(s) a la venta.', messages.SUCCESS)


# =====================================================================
# PEDIDOS (con sus canciones adentro)
# =====================================================================
class DetallePedidoInline(admin.TabularInline):
    """
    Las canciones del pedido se ven y se editan DENTRO del formulario del
    pedido, en forma de tabla (TabularInline). Se pueden agregar filas
    nuevas o marcar "Eliminar" en las existentes.
    """

    model = DetallePedido
    extra = 0                         # No mostrar filas vacías de más
    fields = ('cancion', 'precio_unitario')
    autocomplete_fields = ('cancion',)  # Buscador en vez de una lista enorme (usa search_fields de CancionAdmin)
    verbose_name = 'canción del pedido'
    verbose_name_plural = 'Canciones del pedido'


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    """Consulta de pedidos, sus canciones y cambio de estado (PENDIENTE / PAGADO / CANCELADO)."""

    list_display = ('numero', 'usuario', 'fecha_pedido', 'estado_color', 'num_canciones', 'cupon', 'descuento', 'total')
    list_display_links = ('numero',)
    # Nota: NO se usa date_hierarchy (barra de año/mes/día). Esa barra le pide a
    # MySQL convertir fechas a la zona horaria America/Bogota, y el MySQL de
    # Laragon no trae instaladas las tablas de zonas horarias -> ValueError
    # "Database returned an invalid datetime value". El filtro 'fecha_pedido'
    # de list_filter sí funciona porque solo compara rangos de fechas.
    list_filter = ('estado', 'fecha_pedido')
    search_fields = ('usuario__username', 'usuario__email', 'usuario__first_name')
    list_select_related = ('usuario',)
    inlines = [DetallePedidoInline]
    actions = ['marcar_pagados', 'marcar_cancelados']

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(cantidad=Count('detalles'))

    def get_readonly_fields(self, request, obj=None):
        """
        El total SIEMPRE se calcula solo (suma de las canciones), nunca a mano.
        La fecha la pone el sistema. Y el cliente de un pedido existente no se
        cambia (sería pasarle la compra a otra persona).
        """
        if obj is None:                       # Creando un pedido nuevo
            return ('subtotal', 'descuento', 'total')
        return ('usuario', 'fecha_pedido', 'subtotal', 'descuento', 'total')

    @admin.display(description='Pedido', ordering='id')
    def numero(self, pedido):
        return f'#{pedido.id}'

    @admin.display(description='Canciones', ordering='cantidad')
    def num_canciones(self, pedido):
        return pedido.cantidad

    @admin.display(description='Estado', ordering='estado')
    def estado_color(self, pedido):
        """Estado como etiqueta de color (los colores están en admin_electrox.css)."""
        return format_html('<span class="ex-estado ex-estado-{}">{}</span>',
                           pedido.estado.lower(), pedido.get_estado_display())

    def save_related(self, request, form, formsets, change):
        """
        Se ejecuta después de guardar las canciones del pedido (el inline).
        Aquí se recalcula el total para que siempre coincida con las canciones.
        """
        super().save_related(request, form, formsets, change)
        form.instance.recalcular_total()

    @admin.action(description='Marcar como PAGADOS los pedidos seleccionados')
    def marcar_pagados(self, request, queryset):
        """Usa Pedido.pagar(), que valida que tenga canciones y que estén disponibles."""
        pagados = 0
        for pedido in queryset.filter(estado=Pedido.Estado.PENDIENTE):
            try:
                pedido.pagar()
                pagados += 1
            except ValidationError as error:
                self.message_user(request, f'Pedido #{pedido.id}: {" ".join(error.messages)}', messages.ERROR)
        if pagados:
            self.message_user(request, f'{pagados} pedido(s) marcado(s) como pagado(s).', messages.SUCCESS)

    @admin.action(description='Marcar como CANCELADOS los pedidos seleccionados')
    def marcar_cancelados(self, request, queryset):
        cantidad = queryset.exclude(estado=Pedido.Estado.CANCELADO).update(estado=Pedido.Estado.CANCELADO)
        self.message_user(request, f'{cantidad} pedido(s) cancelado(s).', messages.SUCCESS)


# =====================================================================
# DETALLES DE PEDIDO (vista de ventas por canción)
# =====================================================================
@admin.register(DetallePedido)
class DetallePedidoAdmin(admin.ModelAdmin):
    """
    Líneas de los pedidos: útil para revisar qué se vendió y a qué precio.
    Cada vez que se crea, edita o borra una línea se recalcula el total del pedido.
    """

    list_display = ('pedido', 'cancion', 'cliente', 'estado_pedido', 'precio_unitario')
    list_filter = ('pedido__estado',)
    search_fields = ('cancion__titulo', 'cancion__artista', 'pedido__usuario__username')
    list_select_related = ('pedido__usuario', 'cancion')   # Evita consultas extra (N+1)
    autocomplete_fields = ('pedido', 'cancion')

    @admin.display(description='Cliente', ordering='pedido__usuario__username')
    def cliente(self, detalle):
        return detalle.pedido.usuario.username

    @admin.display(description='Estado del pedido', ordering='pedido__estado')
    def estado_pedido(self, detalle):
        return detalle.pedido.get_estado_display()

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        obj.pedido.recalcular_total()

    def delete_model(self, request, obj):
        pedido = obj.pedido
        super().delete_model(request, obj)
        pedido.recalcular_total()

    def delete_queryset(self, request, queryset):
        """Borrado masivo (acción "Eliminar seleccionados"): recalcula cada pedido afectado."""
        pedidos = list(Pedido.objects.filter(detalles__in=queryset).distinct())
        super().delete_queryset(request, queryset)
        for pedido in pedidos:
            pedido.recalcular_total()


# =====================================================================
# PLAYLISTS
# =====================================================================
@admin.register(Playlist)
class PlaylistAdmin(admin.ModelAdmin):
    """Consulta de las playlists de los usuarios."""

    list_display = ('nombre', 'usuario', 'cantidad_canciones', 'fecha_creacion')
    search_fields = ('nombre', 'usuario__username')
    list_select_related = ('usuario',)
    filter_horizontal = ('canciones',)    # Selector de dos columnas para la relación N a N

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(total_canciones=Count('canciones'))

    @admin.display(description='Canciones', ordering='total_canciones')
    def cantidad_canciones(self, playlist):
        return playlist.total_canciones


# =====================================================================
# CUPONES DE DESCUENTO
# =====================================================================
@admin.register(Cupon)
class CuponAdmin(admin.ModelAdmin):
    """Crear y administrar códigos de descuento (ej. ELECTRO10)."""

    list_display = ('codigo', 'porcentaje_texto', 'activo', 'fecha_fin', 'usos_texto', 'vigente')
    list_filter = ('activo',)
    search_fields = ('codigo', 'descripcion')
    list_editable = ('activo',)

    @admin.display(description='Descuento', ordering='porcentaje')
    def porcentaje_texto(self, cupon):
        return f'{cupon.porcentaje} %'

    @admin.display(description='Usos')
    def usos_texto(self, cupon):
        return f'{cupon.usos} / {cupon.usos_maximos}' if cupon.usos_maximos else f'{cupon.usos} / ilimitado'

    @admin.display(description='¿Se puede usar hoy?', boolean=True)
    def vigente(self, cupon):
        try:
            cupon.validar()
            return True
        except ValidationError:
            return False


# =====================================================================
# RESEÑAS (moderación)
# =====================================================================
@admin.register(Resena)
class ResenaAdmin(admin.ModelAdmin):
    """El administrador puede leer y eliminar reseñas inapropiadas."""

    list_display = ('cancion', 'usuario', 'estrellas', 'comentario_corto', 'fecha')
    list_filter = ('calificacion', 'fecha')
    search_fields = ('cancion__titulo', 'usuario__username', 'comentario')
    list_select_related = ('cancion', 'usuario')
    autocomplete_fields = ('cancion',)

    @admin.display(description='Calificación', ordering='calificacion')
    def estrellas(self, resena):
        return '★' * resena.calificacion + '☆' * (5 - resena.calificacion)

    @admin.display(description='Comentario')
    def comentario_corto(self, resena):
        return (resena.comentario[:60] + '…') if len(resena.comentario) > 60 else resena.comentario


# =====================================================================
# FAVORITOS (solo consulta)
# =====================================================================
@admin.register(Favorito)
class FavoritoAdmin(admin.ModelAdmin):
    """Qué canciones guardan los clientes en su lista de deseos (útil para promociones)."""

    list_display = ('cancion', 'usuario', 'fecha')
    search_fields = ('cancion__titulo', 'usuario__username')
    list_select_related = ('cancion', 'usuario')
