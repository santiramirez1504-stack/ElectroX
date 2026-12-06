"""
Vistas de cuentas. El login, logout y las contraseñas usan las vistas de
Django (ver cuentas/urls.py). Aquí están el registro y el perfil.
"""
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from tienda.models import Cancion, Pedido

from .forms import PerfilForm, RegistroForm


def registro(request):
    """Registro de un cliente. Si todo está bien crea el usuario y le inicia sesión."""
    # Si ya tiene sesión no necesita registrarse
    if request.user.is_authenticated:
        return redirect('inicio')

    if request.method == 'POST':
        formulario = RegistroForm(request.POST)
        if formulario.is_valid():
            usuario = formulario.save()   # guarda la contraseña cifrada
            login(request, usuario)       # entra de una vez
            messages.success(request, f'¡Bienvenido a ElectroX, {usuario.first_name}!')
            return redirect('inicio')
    else:
        formulario = RegistroForm()

    return render(request, 'cuentas/registro.html', {'formulario': formulario})


@login_required
def perfil(request):
    """Perfil: resumen de lo que ha hecho y formulario para editar sus datos."""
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
