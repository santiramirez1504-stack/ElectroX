"""
Rutas principales del proyecto. Aquí solo reparto a cada app:
/admin/ para el panel, /accounts/ para cuentas y / para la tienda.
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

# Títulos del panel de administración
admin.site.site_header = 'ElectroX - Administración'
admin.site.site_title = 'ElectroX Admin'
admin.site.index_title = 'Gestión de la tienda'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('cuentas.urls')),
    path('', include('tienda.urls')),
]

# Para ver portadas y muestras en desarrollo (con DEBUG=False no hace nada)
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
