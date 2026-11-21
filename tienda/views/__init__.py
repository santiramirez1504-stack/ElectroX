"""
=====================================================================
 ElectroX - Vistas de la tienda (paquete tienda/views/)
=====================================================================

Una VISTA es una función que recibe la petición del navegador
(`request`) y devuelve una respuesta (normalmente una página HTML).

Flujo de una petición en Django (patrón MVT: Modelo - Vista - Template):

    Navegador --> urls.py --> VISTA --> consulta MODELOS (MySQL)
                                  |
                                  +--> llena una PLANTILLA HTML --> Navegador

Las vistas están divididas en archivos por tema (modularización), para
que cada archivo sea corto y fácil de entender:

    utilidades.py      funciones de apoyo compartidas
    catalogo.py        inicio, explorar, catálogo, ficha, artista, ayuda
    carrito.py         agregar, ver, quitar, vaciar, cupones, pagar
    biblioteca.py      biblioteca, escuchar/descargar, playlists, favoritos
    resenas.py         calificar y comentar canciones
    pedidos.py         historial, detalle y factura
    administrador.py   panel de ventas y archivos privados (solo admin)

Este __init__.py importa todas las vistas para que urls.py las pueda
usar como `views.inicio`, `views.ver_carrito`, etc., sin importar en qué
archivo estén.

Decoradores usados en las vistas:
    @login_required         -> si no hay sesión, envía al login (LOGIN_URL).
    @require_POST           -> solo acepta formularios (POST). Las acciones que
                               CAMBIAN datos nunca se hacen con un simple enlace
                               (GET), así quedan protegidas por el token CSRF.
    @staff_member_required  -> solo usuarios administradores (is_staff).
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
