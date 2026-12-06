"""
Formularios de cuentas. RegistroForm hereda de UserCreationForm, que ya
trae usuario y contraseñas, y le agrego nombre y correo.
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
        # Las contraseñas ya vienen de UserCreationForm
        fields = ('username', 'first_name', 'email')

    def clean_email(self):
        """Que el correo no esté registrado."""
        email = self.cleaned_data['email'].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Ya existe una cuenta con este correo.')
        return email


class PerfilForm(forms.ModelForm):
    """Editar nombre, apellido y correo."""

    email = forms.EmailField(label='Correo electrónico')

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email')
        labels = {'first_name': 'Nombre', 'last_name': 'Apellido'}

    def clean_email(self):
        """Que el correo no lo tenga otro usuario."""
        email = self.cleaned_data['email'].lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Ese correo ya lo usa otra cuenta.')
        return email
