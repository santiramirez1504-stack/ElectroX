"""
Vistas de la tienda. Las separé en archivos por tema para que sea más fácil
encontrarlas:

    catalogo.py        inicio, catálogo, ficha de la canción, artista, ayuda
    carrito.py         carrito, cupones y pago
    biblioteca.py      biblioteca, descargas, playlists y favoritos
    resenas.py         reseñas
    pedidos.py         historial y factura
    administrador.py   panel de ventas (solo admin)
    utilidades.py      funciones que comparten varias vistas

Aquí las importo todas para usarlas en urls.py como views.inicio, etc.

Decoradores que uso:
    @login_required         tiene que haber iniciado sesión
    @require_POST           solo acepta formularios, así lo protege el CSRF
    @staff_member_required  solo administradores
"""
from .administrador import archivo_privado_admin, panel_ventas
from .biblioteca import (
    agregar_a_playlist, alternar_favorito, archivo_cancion, biblioteca, eliminar_playlist,
    mis_favoritos, mis_playlists, quitar_de_playlist, ver_playlist,
)
from .carrito import (
    aplicar_cupon, crear_pedido, pagar_carrito, quitar_cupon, quitar_del_carrito,
    vaciar_carrito, ver_carrito,
)
from .catalogo import artista, ayuda, detalle_cancion, explorar, inicio, lista_canciones
from .pedidos import factura, mis_pedidos, ver_pedido
from .resenas import eliminar_resena, guardar_resena
