from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError


class Cancion(models.Model):
    titulo = models.CharField(max_length=150)
    artista = models.CharField(max_length=120)
    album = models.CharField(max_length=150)
    genero = models.CharField(max_length=80)
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    duracion = models.DurationField()
    fecha_lanzamiento = models.DateField()
    disponible = models.BooleanField(default=True)

    class Meta:
        db_table = 'cancion'

    def __str__(self):
        return self.titulo


class Pedido(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = 'PENDIENTE', 'Pendiente'
        PAGADO = 'PAGADO', 'Pagado'
        CANCELADO = 'CANCELADO', 'Cancelado'

    usuario = models.ForeignKey(User, on_delete=models.PROTECT, related_name='pedidos')
    fecha_pedido = models.DateTimeField(auto_now_add=True)
    estado = models.CharField(max_length=15, choices=Estado.choices, default=Estado.PENDIENTE)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        db_table = 'pedido'

    def __str__(self):
        return f'Pedido #{self.id} - {self.usuario.username}'

    def recalcular_total(self):
        self.total = sum(d.precio_unitario for d in self.detalles.all())
        self.save()


class DetallePedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name='detalles')
    cancion = models.ForeignKey(Cancion, on_delete=models.PROTECT)
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        db_table = 'detalle_pedido'
        unique_together = ('pedido', 'cancion')

    def clean(self):
        if not self.cancion.disponible:
            raise ValidationError(f'La canción "{self.cancion.titulo}" no está disponible para la venta.')

    def save(self, *args, **kwargs):
        self.full_clean()
        if not self.precio_unitario:
            self.precio_unitario = self.cancion.precio
        super().save(*args, **kwargs)