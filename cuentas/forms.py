"""
=====================================================================
 ElectroX - Formularios de cuentas (cuentas/forms.py)
=====================================================================

Un "Form" de Django describe los campos de un formulario HTML y sabe:
  - dibujarse en la plantilla,
  - validar lo que escribió el usuario,
  - mostrar los errores en español junto a cada campo.

UserCreationForm (de Django) ya trae: usuario, contraseña y confirmación
de contraseña, y aplica las reglas de AUTH_PASSWORD_VALIDATORS. Aquí lo
EXTENDEMOS (herencia) para pedir también nombre y correo.
"""
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User


class RegistroForm(UserCreationForm):
    """Formulario de registro de un cliente nuevo."""

    first_name = forms.CharField(label='Nombre', max_length=150)
    email = forms.EmailField(label='Correo electrónico')

    class Meta(UserCreationForm.Meta):
        model = User
        # Orden en que se muestran los campos (las contraseñas las agrega el padre).
        fields = ('username', 'first_name', 'email')

    def clean_email(self):
        """
        Validación extra: el correo no puede estar registrado.
        Django llama automáticamente a clean_<campo>() al validar.
        """
        email = self.cleaned_data['email'].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Ya existe una cuenta con este correo.')
        return email


class PerfilForm(forms.ModelForm):
    """Editar los datos personales del usuario (no la contraseña)."""

    email = forms.EmailField(label='Correo electrónico')

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email')
        labels = {'first_name': 'Nombre', 'last_name': 'Apellido'}

    def clean_email(self):
        """El correo no puede pertenecer a OTRO usuario (el propio sí se permite)."""
        email = self.cleaned_data['email'].lower()
        # self.instance es el usuario que se está editando; se excluye de la búsqueda.
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Ese correo ya lo usa otra cuenta.')
        return email
