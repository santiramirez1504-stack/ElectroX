"""
=====================================================================
 ElectroX - Formularios de la tienda (tienda/forms.py)
=====================================================================

ModelForm = formulario construido automáticamente a partir de un modelo:
toma los campos indicados en Meta.fields, con sus tipos y validaciones.
"""
from django import forms

from .models import Playlist, Resena


class PlaylistForm(forms.ModelForm):
    """Crear una playlist: solo pide nombre y descripción."""

    class Meta:
        model = Playlist
        fields = ('nombre', 'descripcion')
        widgets = {
            'nombre': forms.TextInput(attrs={'placeholder': 'Ej: Para entrenar'}),
            'descripcion': forms.TextInput(attrs={'placeholder': 'Opcional'}),
        }

    def __init__(self, *args, usuario=None, **kwargs):
        # La vista nos pasa el usuario para poder validar nombres repetidos.
        super().__init__(*args, **kwargs)
        self.usuario = usuario

    def clean_nombre(self):
        nombre = self.cleaned_data['nombre'].strip()
        if self.usuario and Playlist.objects.filter(usuario=self.usuario, nombre__iexact=nombre).exists():
            raise forms.ValidationError('Ya tienes una playlist con ese nombre.')
        return nombre


class ResenaForm(forms.ModelForm):
    """Calificar una canción: estrellas (1 a 5) y comentario opcional."""

    # RadioSelect dibuja un botón por opción; el CSS los convierte en estrellas.
    calificacion = forms.TypedChoiceField(
        label='Tu calificación',
        choices=[(5, '5'), (4, '4'), (3, '3'), (2, '2'), (1, '1')],
        coerce=int,                      # Convierte el texto "4" en el número 4
        widget=forms.RadioSelect(attrs={'class': 'estrellas-input'}),
    )

    class Meta:
        model = Resena
        fields = ('calificacion', 'comentario')
        widgets = {
            'comentario': forms.Textarea(attrs={'rows': 3, 'placeholder': '¿Qué te pareció esta canción? (opcional)'}),
        }


class CuponForm(forms.Form):
    """Campo para escribir un código de descuento en el carrito."""

    codigo = forms.CharField(label='Cupón de descuento', max_length=30,
                             widget=forms.TextInput(attrs={'placeholder': 'Ej: ELECTRO10'}))
