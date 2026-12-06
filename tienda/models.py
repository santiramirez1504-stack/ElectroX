"""
Modelos de la tienda. Cada clase es una tabla en MySQL.

Lo más importante:
- El carrito es un pedido en estado PENDIENTE y al pagar pasa a PAGADO.
- La biblioteca son las canciones de los pedidos pagados.
- Playlist y Cancion son muchos a muchos (Django crea la tabla intermedia).

Si cambio algo aquí tengo que correr makemigrations y migrate.
"""
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone

from .archivos import AlmacenamientoPrivado, ValidadorTamano


# CANCIÓN
class CancionQuerySet(models.QuerySet):
    """Consultas que uso mucho, para no repetir los filtros en cada vista."""

    def disponibles(self):
        """Canciones a la venta."""
        return self.filter(disponible=True)

    def compradas_por(self, usuario):
        """
        Canciones que el usuario ya pagó (su biblioteca). Va de la canción al
        detalle y luego al pedido. distinct para que no se repitan.
        """
        return self.filter(
            ventas__pedido__usuario=usuario,
            ventas__pedido__estado=Pedido.Estado.PAGADO,
        ).distinct()

    def con_estadisticas(self):
        """
        Le agrega a cada canción el promedio de estrellas, cuántas reseñas tiene
        y cuántas veces se vendió. distinct=True porque al unir reseñas y ventas
        las filas se duplican.
        """
        return self.annotate(
            promedio=Avg('resenas__calificacion'),
            num_resenas=Count('resenas', distinct=True),
            num_ventas=Count('ventas', filter=Q(ventas__pedido__estado=Pedido.Estado.PAGADO), distinct=True),
        )


class Cancion(models.Model):
    """Canción de la tienda."""

    titulo = models.CharField('título', max_length=150)
    artista = models.CharField(max_length=120)
    album = models.CharField('álbum', max_length=150)
    genero = models.CharField('género', max_length=80)
    # Decimal y no float para que no haya errores de redondeo con la plata
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    duracion = models.DurationField('duración')
    fecha_lanzamiento = models.DateField('fecha de lanzamiento')
    # Si el admin la desmarca ya no se vende, pero sigue en los pedidos viejos
    disponible = models.BooleanField(default=True)

    # Archivos (son opcionales). En la BD solo queda la ruta.
    # Portada: pública
    portada = models.FileField(
        upload_to='portadas/', blank=True,
        validators=[
            FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp']),
            ValidadorTamano(settings.MAX_MB_PORTADA),
        ],
        help_text='Imagen JPG, PNG o WEBP del álbum.',
    )
    # Muestra: pública, se escucha antes de comprar
    muestra = models.FileField(
        'muestra de audio', upload_to='muestras/', blank=True,
        validators=[FileExtensionValidator(['mp3', 'wav', 'ogg']), ValidadorTamano(settings.MAX_MB_AUDIO)],
        help_text='Fragmento corto (MP3, WAV u OGG) que se puede escuchar sin comprar.',
    )
    # Canción completa: privada, solo para quien la compró
    archivo = models.FileField(
        'canción completa', upload_to='canciones/', blank=True,
        storage=AlmacenamientoPrivado(),
        validators=[FileExtensionValidator(['mp3', 'wav', 'ogg']), ValidadorTamano(settings.MAX_MB_AUDIO)],
        help_text='Archivo completo que recibe el cliente al comprar.',
    )

    # Portada y muestra de iTunes. Solo guardo el link, el navegador las carga
    # desde Apple, así no guardo copias de las canciones.
    portada_url = models.URLField('portada (URL externa)', max_length=500, blank=True)
    muestra_url = models.URLField('muestra (URL externa)', max_length=500, blank=True)

    destacada = models.BooleanField(default=False, help_text='Mostrar en el banner de la página de inicio.')

    # Para poder usar Cancion.objects.disponibles(), etc.
    objects = CancionQuerySet.as_manager()

    class Meta:
        db_table = 'cancion'
        verbose_name = 'canción'
        verbose_name_plural = 'canciones'
        ordering = ['artista', 'titulo']

    def __str__(self):
        return f'{self.titulo} - {self.artista}'

    @property
    def url_portada(self):
        """La portada subida o, si no hay, la de iTunes."""
        return self.portada.url if self.portada else self.portada_url

    @property
    def url_muestra(self):
        """La muestra subida o la de iTunes."""
        return self.muestra.url if self.muestra else self.muestra_url

    @property
    def duracion_texto(self):
        """Duración como 3:45."""
        segundos = int(self.duracion.total_seconds())
        return f'{segundos // 60}:{segundos % 60:02d}'


# CUPÓN DE DESCUENTO
class Cupon(models.Model):
    """Cupón de descuento que crea el admin. Descuenta un porcentaje del subtotal."""

    # No puede haber dos cupones con el mismo código
    codigo = models.CharField('código', max_length=30, unique=True,
                              help_text='Se guarda en MAYÚSCULAS. Ej: ELECTRO10')
    descripcion = models.CharField('descripción', max_length=150, blank=True)
    # Entre 1 % y 90 %
    porcentaje = models.PositiveSmallIntegerField(
        'porcentaje de descuento', validators=[MinValueValidator(1), MaxValueValidator(90)]
    )
    activo = models.BooleanField(default=True)
    fecha_fin = models.DateField('válido hasta', null=True, blank=True,
                                 help_text='Vacío = no vence.')
    usos_maximos = models.PositiveIntegerField('usos máximos', null=True, blank=True,
                                               help_text='Vacío = usos ilimitados.')

    class Meta:
        db_table = 'cupon'
        verbose_name = 'cupón'
        verbose_name_plural = 'cupones'
        ordering = ['codigo']

    def __str__(self):
        return f'{self.codigo} (-{self.porcentaje}%)'

    def save(self, *args, **kwargs):
        self.codigo = self.codigo.strip().upper()   # siempre en mayúsculas
        super().save(*args, **kwargs)

    @property
    def usos(self):
        """Pedidos pagados que usaron el cupón."""
        return self.pedidos.filter(estado=Pedido.Estado.PAGADO).count()

    def validar(self):
        """Revisa que el cupón esté activo, no esté vencido y tenga usos. Si no, lanza el error."""
        if not self.activo:
            raise ValidationError('Este cupón no está activo.')
        if self.fecha_fin and self.fecha_fin < timezone.localdate():
            raise ValidationError('Este cupón ya venció.')
        if self.usos_maximos is not None and self.usos >= self.usos_maximos:
            raise ValidationError('Este cupón ya alcanzó su límite de usos.')


# PEDIDO
class Pedido(models.Model):
    """Compra de un usuario. Mientras está PENDIENTE es el carrito."""

    class Estado(models.TextChoices):
        PENDIENTE = 'PENDIENTE', 'Pendiente'
        PAGADO = 'PAGADO', 'Pagado'
        CANCELADO = 'CANCELADO', 'Cancelado'

    # PROTECT: no deja borrar un usuario que tenga pedidos
    usuario = models.ForeignKey(User, on_delete=models.PROTECT, related_name='pedidos')
    fecha_pedido = models.DateTimeField('fecha del pedido', auto_now_add=True)
    estado = models.CharField(max_length=15, choices=Estado.choices, default=Estado.PENDIENTE)
    # Si se borra el cupón el pedido queda sin cupón
    cupon = models.ForeignKey(Cupon, on_delete=models.SET_NULL, null=True, blank=True,
                              related_name='pedidos', verbose_name='cupón')
    # total = subtotal - descuento
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    descuento = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        db_table = 'pedido'
        verbose_name = 'pedido'
        verbose_name_plural = 'pedidos'
        ordering = ['-fecha_pedido']         # los más nuevos primero

    def __str__(self):
        return f'Pedido #{self.id} - {self.usuario.username}'

    @classmethod
    def carrito_de(cls, usuario):
        """Devuelve el carrito del usuario y si no tiene lo crea (solo hay uno)."""
        carrito = cls.objects.filter(usuario=usuario, estado=cls.Estado.PENDIENTE).first()
        if carrito is None:
            carrito = cls.objects.create(usuario=usuario)
        return carrito

    @property
    def numero_factura(self):
        """Ej: pedido 7 -> FAC-000007"""
        return f'FAC-{self.id:06d}'

    def recalcular_total(self):
        """
        Subtotal = suma de los precios, descuento = subtotal x % del cupón,
        total = subtotal - descuento. La suma la hace MySQL con aggregate.
        """
        suma = self.detalles.aggregate(total=Sum('precio_unitario'))['total']
        self.subtotal = suma or Decimal('0')      # si está vacío la suma da None
        if self.cupon:
            # redondeado a pesos, sin centavos
            self.descuento = (self.subtotal * self.cupon.porcentaje / 100).quantize(Decimal('1'))
        else:
            self.descuento = Decimal('0')
        self.total = self.subtotal - self.descuento
        self.save(update_fields=['subtotal', 'descuento', 'total'])

    def aplicar_cupon(self, codigo):
        """Busca el cupón por el código, lo valida y recalcula el total."""
        cupon = Cupon.objects.filter(codigo__iexact=codigo.strip()).first()
        if cupon is None:
            raise ValidationError('Ese código de cupón no existe.')
        cupon.validar()
        self.cupon = cupon
        self.save(update_fields=['cupon'])
        self.recalcular_total()
        return cupon

    def quitar_cupon(self):
        self.cupon = None
        self.save(update_fields=['cupon'])
        self.recalcular_total()

    def pagar(self):
        """
        Paga el carrito (el pago es simulado). Antes revisa que tenga canciones
        y que sigan disponibles.
        """
        if self.estado != self.Estado.PENDIENTE:
            raise ValidationError('Este pedido ya fue procesado.')

        detalles = list(self.detalles.select_related('cancion'))
        if not detalles:
            raise ValidationError('Tu carrito está vacío.')

        retiradas = [d.cancion.titulo for d in detalles if not d.cancion.disponible]
        if retiradas:
            raise ValidationError(
                'Estas canciones ya no están disponibles, quítalas del carrito: '
                + ', '.join(retiradas)
            )

        # Reviso otra vez el cupón por si se venció mientras tanto
        if self.cupon:
            try:
                self.cupon.validar()
            except ValidationError as error:
                self.quitar_cupon()
                raise ValidationError(f'{" ".join(error.messages)} Se quitó del carrito; revisa el nuevo total.')

        self.recalcular_total()
        self.estado = self.Estado.PAGADO
        self.save(update_fields=['estado'])


# DETALLE DEL PEDIDO
class DetallePedido(models.Model):
    """
    Una canción dentro de un pedido. Guardo el precio de ese momento para que
    la factura no cambie si después cambian el precio.
    """

    # Si se borra el pedido se borran sus detalles
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name='detalles')
    # No deja borrar una canción que ya se vendió
    cancion = models.ForeignKey(
        Cancion, on_delete=models.PROTECT, related_name='ventas', verbose_name='canción'
    )
    # Si se deja vacío toma el precio actual de la canción
    precio_unitario = models.DecimalField(
        'precio unitario', max_digits=10, decimal_places=2, blank=True,
        help_text='Déjalo vacío para usar el precio actual de la canción.',
    )

    class Meta:
        db_table = 'detalle_pedido'
        verbose_name = 'detalle de pedido'
        verbose_name_plural = 'detalles de pedido'
        # La misma canción no puede estar dos veces en un pedido
        unique_together = ('pedido', 'cancion')

    def __str__(self):
        return f'{self.cancion.titulo} (${self.precio_unitario})'

    def clean(self):
        """Reglas: la canción tiene que estar disponible y no comprada antes."""
        # Si falta la canción o el pedido Django ya muestra el error
        if self.cancion_id is None or self.pedido_id is None:
            return

        if self.precio_unitario is None:
            self.precio_unitario = self.cancion.precio

        if not self.cancion.disponible:
            raise ValidationError(f'La canción "{self.cancion.titulo}" no está disponible para la venta.')

        ya_comprada = Cancion.objects.compradas_por(self.pedido.usuario).filter(pk=self.cancion.pk)
        if self.pedido.estado == Pedido.Estado.PENDIENTE and ya_comprada.exists():
            raise ValidationError(f'Ya compraste "{self.cancion.titulo}"; está en tu biblioteca.')

    def save(self, *args, **kwargs):
        # Si no tiene precio le pongo el de la canción (antes de validar)
        if self.precio_unitario is None:
            self.precio_unitario = self.cancion.precio
        # full_clean llama a clean(), así las reglas se cumplen desde donde se guarde
        self.full_clean()
        super().save(*args, **kwargs)


# PLAYLIST
class Playlist(models.Model):
    """Playlist del usuario con canciones que ya compró."""

    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='playlists')
    nombre = models.CharField(max_length=80)
    descripcion = models.CharField('descripción', max_length=200, blank=True)
    # Muchos a muchos
    canciones = models.ManyToManyField(Cancion, related_name='playlists', blank=True)
    fecha_creacion = models.DateTimeField('fecha de creación', auto_now_add=True)

    class Meta:
        db_table = 'playlist'
        verbose_name = 'playlist'
        verbose_name_plural = 'playlists'
        ordering = ['nombre']
        # No puede tener dos playlists con el mismo nombre
        constraints = [
            models.UniqueConstraint(fields=['usuario', 'nombre'], name='playlist_nombre_unico_por_usuario'),
        ]

    def __str__(self):
        return f'{self.nombre} ({self.usuario.username})'


# FAVORITO
class Favorito(models.Model):
    """Canción marcada con ♥."""

    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='favoritos')
    cancion = models.ForeignKey(Cancion, on_delete=models.CASCADE, related_name='favoritos',
                                verbose_name='canción')
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'favorito'
        verbose_name = 'favorito'
        verbose_name_plural = 'favoritos'
        ordering = ['-fecha']
        constraints = [
            models.UniqueConstraint(fields=['usuario', 'cancion'], name='favorito_unico'),
        ]

    def __str__(self):
        return f'{self.usuario.username} ♥ {self.cancion.titulo}'


# RESEÑA
class Resena(models.Model):
    """Reseña de 1 a 5 estrellas. Una por usuario y solo si compró la canción."""

    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='resenas')
    cancion = models.ForeignKey(Cancion, on_delete=models.CASCADE, related_name='resenas',
                                verbose_name='canción')
    calificacion = models.PositiveSmallIntegerField(
        'calificación', validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comentario = models.TextField(max_length=500, blank=True)
    fecha = models.DateTimeField(auto_now=True)    # se actualiza al editar

    class Meta:
        db_table = 'resena'
        verbose_name = 'reseña'
        verbose_name_plural = 'reseñas'
        ordering = ['-fecha']
        constraints = [
            models.UniqueConstraint(fields=['usuario', 'cancion'], name='resena_unica_por_usuario'),
        ]

    def __str__(self):
        return f'{self.cancion.titulo}: {self.calificacion}★ ({self.usuario.username})'

    def clean(self):
        """Solo reseña quien compró la canción."""
        if self.usuario_id and self.cancion_id:
            if not Cancion.objects.compradas_por(self.usuario).filter(pk=self.cancion_id).exists():
                raise ValidationError('Solo puedes reseñar canciones que compraste.')
