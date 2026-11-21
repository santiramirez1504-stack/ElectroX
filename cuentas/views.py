"""
=====================================================================
 ElectroX - Vistas de cuentas (cuentas/views.py)
=====================================================================

Inicio/cierre de sesión, cambio y recuperación de contraseña usan las
vistas que ya trae Django (configuradas en cuentas/urls.py). Aquí están
las que Django no trae hechas: registro y perfil.
"""
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from tienda.models import Cancion, Pedido

from .forms import PerfilForm, RegistroForm


def registro(request):
    """
    Registro de un cliente nuevo.

    - GET  (abrir la página):     muestra el formulario vacío.
    - POST (enviar el formulario): valida; si todo está bien crea el
      usuario, inicia su sesión y lo lleva al inicio. Si hay errores,
      vuelve a mostrar el formulario con los mensajes de error.
    """
    # Si ya inició sesión no tiene sentido registrarse otra vez.
    if request.user.is_authenticated:
        return redirect('inicio')

    if request.method == 'POST':
        formulario = RegistroForm(request.POST)
        if formulario.is_valid():
            usuario = formulario.save()   # Crea el usuario con la contraseña cifrada
            login(request, usuario)       # Inicia sesión de una vez
            messages.success(request, f'¡Bienvenido a ElectroX, {usuario.first_name}!')
            return redirect('inicio')
    else:
        formulario = RegistroForm()

    return render(request, 'cuentas/registro.html', {'formulario': formulario})


@login_required
def perfil(request):
    """
    Perfil del usuario: resumen de su actividad y formulario para
    editar nombre, apellido y correo.

    instance=request.user hace que el formulario edite al usuario actual
    (en lugar de crear uno nuevo) y aparezca con sus datos ya llenos.
    """
    if request.method == 'POST':
        formulario = PerfilForm(request.POST, instance=request.user)
        if formulario.is_valid():
            formulario.save()
            messages.success(request, 'Tus datos se actualizaron.')
            return redirect('perfil')
    else:
        formulario = PerfilForm(instance=request.user)

    resumen = {
        'canciones': Cancion.objects.compradas_por(request.user).count(),
        'pedidos': request.user.pedidos.filter(estado=Pedido.Estado.PAGADO).count(),
        'playlists': request.user.playlists.count(),
    }
    return render(request, 'cuentas/perfil.html', {'formulario': formulario, 'resumen': resumen})
