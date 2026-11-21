"""
=====================================================================
 ElectroX - Rutas de la app tienda (tienda/urls.py)
=====================================================================

Cada path() une una dirección con una vista:

    path('ruta/', vista, name='nombre')

El 'name' permite referirse a la ruta sin escribir la dirección a mano:
  - en plantillas:  {% url 'ver_carrito' %}
  - en Python:      redirect('ver_carrito')  o  reverse('ver_carrito')
Si mañana cambiamos '/carrito/' por '/mi-carrito/', nada más se rompe.

Convertidores (lo que va entre < >):
    <int:cancion_id>  captura un número  (/carrito/agregar/5/ -> cancion_id=5)
    <str:nombre>      captura un texto sin '/' (/artista/Avicii/ -> nombre='Avicii')
    <path:nombre>     captura un texto que puede incluir '/'

El tercer argumento opcional (un diccionario) pasa valores fijos a la
vista; así 'escuchar' y 'descargar' usan la misma función.

Las vistas están en el paquete tienda/views/ (un archivo por tema).
"""
from django.urls import path

from . import views

urlpatterns = [
    # Pantallas públicas
    path('', views.inicio, name='inicio'),
    path('explorar/', views.explorar, name='explorar'),
    path('catalogo/', views.lista_canciones, name='lista_canciones'),
    path('cancion/<int:cancion_id>/', views.detalle_cancion, name='detalle_cancion'),
    path('artista/<str:nombre>/', views.artista, name='artista'),
    path('ayuda/', views.ayuda, name='ayuda'),

    # Reseñas
    path('cancion/<int:cancion_id>/resena/', views.guardar_resena, name='guardar_resena'),
    path('cancion/<int:cancion_id>/resena/eliminar/', views.eliminar_resena, name='eliminar_resena'),

    # Carrito
    path('carrito/', views.ver_carrito, name='ver_carrito'),
    path('carrito/agregar/<int:cancion_id>/', views.crear_pedido, name='crear_pedido'),
    path('carrito/quitar/<int:detalle_id>/', views.quitar_del_carrito, name='quitar_del_carrito'),
    path('carrito/vaciar/', views.vaciar_carrito, name='vaciar_carrito'),
    path('carrito/cupon/', views.aplicar_cupon, name='aplicar_cupon'),
    path('carrito/cupon/quitar/', views.quitar_cupon, name='quitar_cupon'),
    path('carrito/pagar/', views.pagar_carrito, name='pagar_carrito'),

    # Biblioteca (escuchar y descargar lo comprado)
    path('biblioteca/', views.biblioteca, name='biblioteca'),
    path('biblioteca/escuchar/<int:cancion_id>/', views.archivo_cancion, {'descargar': False}, name='escuchar_cancion'),
    path('biblioteca/descargar/<int:cancion_id>/', views.archivo_cancion, {'descargar': True}, name='descargar_cancion'),

    # Favoritos
    path('favoritos/', views.mis_favoritos, name='mis_favoritos'),
    path('favoritos/<int:cancion_id>/', views.alternar_favorito, name='alternar_favorito'),

    # Playlists
    path('playlists/', views.mis_playlists, name='mis_playlists'),
    path('playlists/agregar/', views.agregar_a_playlist, name='agregar_a_playlist'),
    path('playlists/<int:playlist_id>/', views.ver_playlist, name='ver_playlist'),
    path('playlists/<int:playlist_id>/quitar/<int:cancion_id>/', views.quitar_de_playlist, name='quitar_de_playlist'),
    path('playlists/<int:playlist_id>/eliminar/', views.eliminar_playlist, name='eliminar_playlist'),

    # Pedidos
    path('pedidos/', views.mis_pedidos, name='mis_pedidos'),
    path('pedidos/<int:pedido_id>/', views.ver_pedido, name='ver_pedido'),
    path('pedidos/<int:pedido_id>/factura/', views.factura, name='factura'),

    # Administrador
    path('panel/', views.panel_ventas, name='panel_ventas'),
    path('panel/archivo/<path:nombre>', views.archivo_privado_admin, name='archivo_privado_admin'),
]
