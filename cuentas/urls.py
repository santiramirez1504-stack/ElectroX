"""
=====================================================================
 ElectroX - Rutas de cuentas (cuentas/urls.py)
=====================================================================

Todas quedan debajo de /accounts/ (ver ElectroX/urls.py):

    /accounts/login/                Iniciar sesión       (LoginView de Django)
    /accounts/logout/               Cerrar sesión        (LogoutView, solo POST)
    /accounts/registro/             Crear cuenta         (vista propia)
    /accounts/perfil/               Ver/editar mis datos (vista propia)
    /accounts/clave/                Cambiar contraseña   (PasswordChangeView)
    /accounts/recuperar/...         Recuperar contraseña olvidada (4 pasos):
        1. recuperar/              El usuario escribe su correo.
        2. recuperar/enviado/      "Te enviamos un correo".
        3. recuperar/<uidb64>/<token>/  Enlace del correo: escribe la clave nueva.
        4. recuperar/listo/        "Tu contraseña fue cambiada".
       El token es de un solo uso y caduca (PASSWORD_RESET_TIMEOUT, 3 días).

/accounts/login/ es la ruta por defecto de LOGIN_URL. Antes no existía y
@login_required llevaba a un error 404: esa era la no conformidad NC-001.

Los nombres 'password_reset_done', 'password_reset_confirm' y
'password_reset_complete' son los que las vistas de Django buscan por
defecto, por eso se usan exactamente así.

Las plantillas de estas vistas están en templates/registration/.
"""
from django.contrib.auth import views as auth_views
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import path, reverse_lazy

from . import views


class CambiarClaveView(SuccessMessageMixin, auth_views.PasswordChangeView):
    """Cambio de contraseña: pide la actual y la nueva dos veces. Mantiene la sesión abierta."""

    template_name = 'registration/cambiar_clave.html'
    success_url = reverse_lazy('perfil')
    success_message = 'Tu contraseña se cambió correctamente.'


urlpatterns = [
    path(
        'login/',
        auth_views.LoginView.as_view(
            template_name='registration/login.html',
            redirect_authenticated_user=True,   # Si ya tiene sesión, no muestra el login
        ),
        name='login',
    ),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('registro/', views.registro, name='registro'),
    path('perfil/', views.perfil, name='perfil'),
    path('clave/', CambiarClaveView.as_view(), name='cambiar_clave'),

    # --- Recuperar contraseña ---
    path(
        'recuperar/',
        auth_views.PasswordResetView.as_view(
            template_name='registration/recuperar_form.html',
            email_template_name='registration/recuperar_correo.txt',        # Versión texto
            html_email_template_name='registration/recuperar_correo.html',  # Versión con diseño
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
