"""
=====================================================================
 ElectroX - Tabla principal de rutas (urls.py del proyecto)
=====================================================================

Cuando el navegador pide una dirección (por ejemplo /catalogo/), Django
recorre esta lista de arriba hacia abajo hasta encontrar la primera
ruta que coincida, y le entrega la petición a esa vista o a esa app.

Aquí solo se "reparte" el tráfico entre las apps:
  /admin/      -> Panel de administración de Django
  /accounts/   -> App 'cuentas' (registro, login, perfil, contraseñas)
  /            -> App 'tienda' (home, catálogo, carrito, biblioteca...)
  /media/      -> Portadas y muestras de audio (solo en desarrollo)

Cada app tiene su propio urls.py con el detalle de sus rutas; así el
proyecto queda modular y cada parte se puede entender por separado.
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

# Textos del encabezado del panel de administración.
admin.site.site_header = 'ElectroX - Administración'
admin.site.site_title = 'ElectroX Admin'
admin.site.index_title = 'Gestión de la tienda'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('cuentas.urls')),
    path('', include('tienda.urls')),
]

# En desarrollo (DEBUG=True) Django sirve los archivos de /media/.
# En producción esto lo hace el servidor web (Nginx, IIS...), que es más rápido.
# static() devuelve una lista vacía cuando DEBUG=False.
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
