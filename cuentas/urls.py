"""
Rutas de cuentas (todas empiezan por /accounts/). Casi todas usan las vistas
que ya trae Django; registro y perfil son mías.
Recuperar contraseña tiene 4 pasos: escribir el correo, aviso de enviado,
enlace del correo para poner la clave nueva y mensaje de listo.
Las plantillas están en templates/registration/.
"""
from django.contrib.auth import views as auth_views
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import path, reverse_lazy

from . import views


class CambiarClaveView(SuccessMessageMixin, auth_views.PasswordChangeView):
    """Cambiar la contraseña sin cerrar la sesión."""

    template_name = 'registration/cambiar_clave.html'
    success_url = reverse_lazy('perfil')
    success_message = 'Tu contraseña se cambió correctamente.'


urlpatterns = [
    path(
        'login/',
        auth_views.LoginView.as_view(
            template_name='registration/login.html',
            redirect_authenticated_user=True,   # si ya entró no le muestra el login
        ),
        name='login',
    ),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('registro/', views.registro, name='registro'),
    path('perfil/', views.perfil, name='perfil'),
    path('clave/', CambiarClaveView.as_view(), name='cambiar_clave'),

    # Recuperar contraseña
    path(
        'recuperar/',
        auth_views.PasswordResetView.as_view(
            template_name='registration/recuperar_form.html',
            email_template_name='registration/recuperar_correo.txt',        # texto plano
            html_email_template_name='registration/recuperar_correo.html',  # con diseño
            subject_template_name='registration/recuperar_asunto.txt',
        ),
        name='password_reset',
    ),
    path(
        'recuperar/enviado/',
        auth_views.PasswordResetDoneView.as_view(template_name='registration/recuperar_enviado.html'),
        name='password_reset_done',
    ),
    path(
        'recuperar/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(template_name='registration/recuperar_confirmar.html'),
        name='password_reset_confirm',
    ),
    path(
        'recuperar/listo/',
        auth_views.PasswordResetCompleteView.as_view(template_name='registration/recuperar_listo.html'),
        name='password_reset_complete',
    ),
]
