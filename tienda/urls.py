from django.urls import path
from . import views

urlpatterns = [
    path('', views.lista_canciones, name='lista_canciones'),
    path('pedido/agregar/<int:cancion_id>/', views.crear_pedido, name='crear_pedido'),
    path('pedido/<int:pedido_id>/', views.ver_pedido, name='ver_pedido'),
]