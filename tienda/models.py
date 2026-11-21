"""
=====================================================================
 ElectroX - Modelos de la tienda (models.py)
=====================================================================

Un "modelo" es una clase de Python que Django convierte en una TABLA de
la base de datos. Cada atributo (CharField, DecimalField, ...) es una
COLUMNA, y cada objeto que se guarda es una FILA.

Tablas de esta app (ver el MER del proyecto):

    auth_user (de Django)          cancion
        |  1                          |  1
        |                             |
        |  N                          |  N
      pedido  1 ---------- N  detalle_pedido

  - Un usuario tiene muchos pedidos.
  - Un pedido tiene muchos detalles (una línea por canción).
  - Una canción puede aparecer en muchos detalles (de distintos pedidos).
  - Un usuario tiene muchas playlists; una playlist tiene muchas canciones
    y una canción puede estar en muchas playlists (relación N a N, tabla
    intermedia playlist_canciones que Django crea sola).
  - Un cupón se puede usar en muchos pedidos (un pedido tiene 0 o 1 cupón).
  - Favorito: usuario <-> canción (lista de deseos).
  - Reseña: un usuario califica (1 a 5) una canción que compró; una por canción.

Idea clave del negocio:
  * El CARRITO de un usuario es su pedido en estado PENDIENTE.
  * Al PAGAR, el pedido pasa a estado PAGADO.
  * La BIBLIOTECA del usuario son todas las canciones de sus pedidos PAGADOS.

Después de cambiar este archivo hay que crear y aplicar migraciones:
    py manage.py makemigrations
    py manage.py migrate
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


# =====================================================================
# CANCIÓN
# =====================================================================
class CancionQuerySet(models.QuerySet):
    """
    Consultas reutilizables sobre canciones.

    Un QuerySet personalizado permite escribir, por ejemplo:
        Cancion.objects.disponibles()
        Cancion.objects.compradas_por(request.user)
    en lugar de repetir los mismos filtros en cada vista.
    """

    def disponibles(self):
        """Canciones que se pueden vender (el admin no las ha retirado)."""
        return self.filter(disponible=True)

    def compradas_por(self, usuario):
        """
        Canciones que el usuario ya pagó = su biblioteca musical.

        'ventas__pedido__...' recorre las relaciones:
            Cancion -> DetallePedido (ventas) -> Pedido -> usuario/estado
        .distinct() evita repetir una canción si aparece en dos pedidos.
        """
        return self.filter(
            ventas__pedido__usuario=usuario,
            ventas__pedido__estado=Pedido.Estado.PAGADO,
        ).distinct()

    def con_estadisticas(self):
        """
        Agrega a cada canción tres columnas calculadas (en UNA sola consulta):
            promedio      -> calificación promedio de sus reseñas (1 a 5) o None
            num_resenas   -> cuántas reseñas tiene
            num_ventas    -> cuántas veces se vendió en pedidos pagados

        distinct=True es necesario porque al unir dos tablas (reseñas y ventas)
        a la vez las filas se multiplican; distinct cuenta cada una una sola vez.
        """
        return self.annotate(
            promedio=Avg('resenas__calificacion'),
            num_resenas=Count('resenas', distinct=True),
            num_ventas=Count('ventas', filter=Q(ventas__pedido__estado=Pedido.Estado.PAGADO), distinct=True),
        )


class Cancion(models.Model):
    """Una canción a la venta en la tienda (tabla 'cancion')."""

    titulo = models.CharField('título', max_length=150)
    artista = models.CharField(max_length=120)
    album = models.CharField('álbum', max_length=150)
    genero = models.CharField('género', max_length=80)
    # DecimalField (no FloatField) para dinero: evita errores de redondeo.
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    # DurationField guarda un intervalo de tiempo, p. ej. 00:03:45.
    duracion = models.DurationField('duración')
    fecha_lanzamiento = models.DateField('fecha de lanzamiento')
    # Si el administrador la desmarca, la canción deja de mostrarse y
    # no se puede comprar, pero sigue en los pedidos antiguos.
    disponible = models.BooleanField(default=True)

    # --- Archivos (todos opcionales: blank=True) ---
    # FileField guarda el archivo en disco y en la BD solo la RUTA (texto).
    # upload_to = subcarpeta donde se guarda.
    # Portada del álbum: pública (MEDIA_ROOT/portadas/).
    portada = models.FileField(
        upload_to='portadas/', blank=True,
        validators=[
            FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp']),
            ValidadorTamano(settings.MAX_MB_PORTADA),
        ],
        help_text='Imagen JPG, PNG o WEBP del álbum.',
    )
    # Muestra corta: pública, cualquiera la puede escuchar antes de comprar.
    muestra = models.FileField(
        'muestra de audio', upload_to='muestras/', blank=True,
        validators=[FileExtensionValidator(['mp3', 'wav', 'ogg']), ValidadorTamano(settings.MAX_MB_AUDIO)],
        help_text='Fragmento corto (MP3, WAV u OGG) que se puede escuchar sin comprar.',
    )
    # Canción completa: PRIVADA. storage=AlmacenamientoPrivado() la guarda
    # fuera de /media/; solo la reciben quienes la compraron.
    archivo = models.FileField(
        'canción completa', upload_to='canciones/', blank=True,
        storage=AlmacenamientoPrivado(),
        validators=[FileExtensionValidator(['mp3', 'wav', 'ogg']), ValidadorTamano(settings.MAX_MB_AUDIO)],
        help_text='Archivo completo que recibe el cliente al comprar.',
    )

    # --- Portada y muestra EXTERNAS (alternativa a subir archivos) ---
    # Para canciones reales se usan la portada y la muestra oficial de 30 s
    # que publica Apple (iTunes Search API). Se guarda solo la DIRECCIÓN: el
    # navegador las carga desde los servidores de Apple, como hacen las
    # tiendas de música reales. No se guardan copias de las canciones.
    portada_url = models.URLField('portada (URL externa)', max_length=500, blank=True)
    muestra_url = models.URLField('muestra (URL externa)', max_length=500, blank=True)

    # Las canciones destacadas aparecen en el banner principal de la portada.
    destacada = models.BooleanField(default=False, help_text='Mostrar en el banner de la página de inicio.')

    # Reemplaza el "manager" por defecto para tener los métodos de arriba.
    objects = CancionQuerySet.as_manager()

    class Meta:
        db_table = 'cancion'                 # Nombre real de la tabla en MySQL
        verbose_name = 'canción'             # Nombre en el panel de administración
        verbose_name_plural = 'canciones'
        ordering = ['artista', 'titulo']     # Orden por defecto en las consultas

    def __str__(self):
        # Texto con el que se muestra el objeto (admin, consola, plantillas).
        return f'{self.titulo} - {self.artista}'

    @property
    def url_portada(self):
        """Dirección de la portada: archivo subido por el admin o, si no hay, la URL externa."""
        return self.portada.url if self.portada else self.portada_url

    @property
    def url_muestra(self):
        """Dirección de la muestra de audio: archivo subido o URL externa ('' si no tiene)."""
        return self.muestra.url if self.muestra else self.muestra_url

    @property
    def duracion_texto(self):
        """Duración en formato m:ss (por ejemplo 3:45) para mostrar en pantalla."""
        segundos = int(self.duracion.total_seconds())
        return f'{segundos // 60}:{segundos % 60:02d}'


# =====================================================================
# CUPÓN DE DESCUENTO
# =====================================================================
class Cupon(models.Model):
    """
    Código de descuento que crea el administrador (tabla 'cupon').
    El cliente lo escribe en el carrito y se descuenta un porcentaje del subtotal.
    """

    # unique=True: no puede haber dos cupones con el mismo código.
    codigo = models.CharField('código', max_length=30, unique=True,
                              help_text='Se guarda en MAYÚSCULAS. Ej: ELECTRO10')
    descripcion = models.CharField('descripción', max_length=150, blank=True)
    # Los validadores limitan el valor permitido (entre 1 % y 90 %).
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
        self.codigo = self.codigo.strip().upper()   # "electro10 " -> "ELECTRO10"
        super().save(*args, **kwargs)

    @property
    def usos(self):
        """Cuántos pedidos PAGADOS usaron este cupón."""
        return self.pedidos.filter(estado=Pedido.Estado.PAGADO).count()

    def validar(self):
        """Lanza ValidationError con el motivo si el cupón no se puede usar hoy."""
        if not self.activo:
            raise ValidationError('Este cupón no está activo.')
        if self.fecha_fin and self.fecha_fin < timezone.localdate():
            raise ValidationError('Este cupón ya venció.')
        if self.usos_maximos is not None and self.usos >= self.usos_maximos:
            raise ValidationError('Este cupón ya alcanzó su límite de usos.')


# =====================================================================
# PEDIDO
# =====================================================================
class Pedido(models.Model):
    """
    Una compra de un usuario (tabla 'pedido').

    Mientras está PENDIENTE funciona como CARRITO de compras.
    """

    class Estado(models.TextChoices):
        # Valor guardado en la BD  /  texto que ve el usuario
        PENDIENTE = 'PENDIENTE', 'Pendiente'
        PAGADO = 'PAGADO', 'Pagado'
        CANCELADO = 'CANCELADO', 'Cancelado'

    # PROTECT: no deja borrar un usuario que tenga pedidos (historial contable).
    usuario = models.ForeignKey(User, on_delete=models.PROTECT, related_name='pedidos')
    # auto_now_add: se llena solo con la fecha/hora en que se crea.
    fecha_pedido = models.DateTimeField('fecha del pedido', auto_now_add=True)
    estado = models.CharField(max_length=15, choices=Estado.choices, default=Estado.PENDIENTE)
    # SET_NULL: si el admin borra el cupón, el pedido se conserva sin cupón.
    cupon = models.ForeignKey(Cupon, on_delete=models.SET_NULL, null=True, blank=True,
                              related_name='pedidos', verbose_name='cupón')
    # Montos: subtotal (suma de canciones) - descuento (cupón) = total a pagar.
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    descuento = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        db_table = 'pedido'
        verbose_name = 'pedido'
        verbose_name_plural = 'pedidos'
        ordering = ['-fecha_pedido']         # El más reciente primero

    def __str__(self):
        return f'Pedido #{self.id} - {self.usuario.username}'

    @classmethod
    def carrito_de(cls, usuario):
        """
        Devuelve el carrito (pedido PENDIENTE) del usuario; si no tiene,
        lo crea. Así cada usuario tiene como máximo un carrito abierto.
        """
        carrito = cls.objects.filter(usuario=usuario, estado=cls.Estado.PENDIENTE).first()
        if carrito is None:
            carrito = cls.objects.create(usuario=usuario)
        return carrito

    @property
    def numero_factura(self):
        """Número de comprobante con formato fijo: pedido 7 -> FAC-000007."""
        return f'FAC-{self.id:06d}'

    def recalcular_total(self):
        """
        Calcula y guarda subtotal, descuento y total:
            subtotal  = suma de los precios de las canciones
            descuento = subtotal x porcentaje del cupón / 100 (redondeado al peso)
            total     = subtotal - descuento
        """
        # aggregate(Sum(...)) hace la suma dentro de MySQL (una sola consulta).
        suma = self.detalles.aggregate(total=Sum('precio_unitario'))['total']
        self.subtotal = suma or Decimal('0')      # Si no hay líneas, la suma es None -> 0
        if self.cupon:
            # quantize(Decimal('1')) redondea a pesos enteros (sin centavos).
            self.descuento = (self.subtotal * self.cupon.porcentaje / 100).quantize(Decimal('1'))
        else:
            self.descuento = Decimal('0')
        self.total = self.subtotal - self.descuento
        self.save(update_fields=['subtotal', 'descuento', 'total'])

    def aplicar_cupon(self, codigo):
        """
        Aplica un cupón al carrito a partir del código que escribió el cliente.
        Lanza ValidationError si el código no existe o no es válido.
        """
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
        Confirma la compra: el carrito pasa a PAGADO.

        Nota: el pago es SIMULADO (no hay pasarela real como PSE o tarjeta).
        Antes de pagar se valida que el carrito tenga canciones y que todas
        sigan disponibles. Si algo falla se lanza ValidationError, y la
        vista muestra el mensaje al usuario.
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

        # El cupón pudo vencer o agotarse desde que se aplicó: se revisa otra vez.
        if self.cupon:
            try:
                self.cupon.validar()
            except ValidationError as error:
                self.quitar_cupon()
                raise ValidationError(f'{" ".join(error.messages)} Se quitó del carrito; revisa el nuevo total.')

        self.recalcular_total()
        self.estado = self.Estado.PAGADO
        self.save(update_fields=['estado'])


# =====================================================================
# DETALLE DEL PEDIDO
# =====================================================================
class DetallePedido(models.Model):
    """
    Una línea de un pedido: qué canción y a qué precio (tabla 'detalle_pedido').

    Se guarda el precio_unitario aparte del precio de la canción para que,
    si el administrador cambia el precio después, el pedido conserve el
    precio con el que se compró.
    """

    # CASCADE: si se borra el pedido, se borran sus líneas.
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name='detalles')
    # PROTECT: no se puede borrar una canción que ya se vendió.
    cancion = models.ForeignKey(
        Cancion, on_delete=models.PROTECT, related_name='ventas', verbose_name='canción'
    )
    # blank=True: en los formularios (admin) se puede dejar vacío y se toma
    # automáticamente el precio actual de la canción (ver clean() y save()).
    precio_unitario = models.DecimalField(
        'precio unitario', max_digits=10, decimal_places=2, blank=True,
        help_text='Déjalo vacío para usar el precio actual de la canción.',
    )

    class Meta:
        db_table = 'detalle_pedido'
        verbose_name = 'detalle de pedido'
        verbose_name_plural = 'detalles de pedido'
        # Una misma canción no puede estar dos veces en el mismo pedido.
        unique_together = ('pedido', 'cancion')

    def __str__(self):
        return f'{self.cancion.titulo} (${self.precio_unitario})'

    def clean(self):
        """
        Reglas de negocio que se revisan antes de guardar.
        Django llama a clean() desde full_clean() (ver save()).
        """
        # Si en el formulario falta la canción o el pedido, Django ya muestra
        # "Este campo es obligatorio"; aquí no hay nada más que revisar.
        # (Se usa cancion_id porque self.cancion lanzaría un error si está vacío.)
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
        # 1) Si no se indicó precio, se toma el precio actual de la canción.
        #    (Esto va ANTES de full_clean porque el precio es obligatorio.)
        if self.precio_unitario is None:
            self.precio_unitario = self.cancion.precio
        # 2) full_clean() valida campos, unique_together y llama a clean().
        #    Así las reglas se cumplen sin importar desde dónde se guarde
        #    (vista, admin, consola o pruebas).
        self.full_clean()
        super().save(*args, **kwargs)


# =====================================================================
# PLAYLIST
# =====================================================================
class Playlist(models.Model):
    """
    Lista de reproducción que arma un usuario con canciones de SU
    biblioteca (solo canciones que ya compró). Tabla 'playlist'.
    """

    # CASCADE: si se borra el usuario, se borran sus playlists.
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='playlists')
    nombre = models.CharField(max_length=80)
    descripcion = models.CharField('descripción', max_length=200, blank=True)
    # ManyToManyField = relación N a N. Django crea sola la tabla intermedia.
    canciones = models.ManyToManyField(Cancion, related_name='playlists', blank=True)
    fecha_creacion = models.DateTimeField('fecha de creación', auto_now_add=True)

    class Meta:
        db_table = 'playlist'
        verbose_name = 'playlist'
        verbose_name_plural = 'playlists'
        ordering = ['nombre']
        # Un usuario no puede tener dos playlists con el mismo nombre.
        constraints = [
            models.UniqueConstraint(fields=['usuario', 'nombre'], name='playlist_nombre_unico_por_usuario'),
        ]

    def __str__(self):
        return f'{self.nombre} ({self.usuario.username})'


# =====================================================================
# FAVORITO (lista de deseos)
# =====================================================================
class Favorito(models.Model):
    """Canción que un usuario marcó con el corazón para comprarla después (tabla 'favorito')."""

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


# =====================================================================
# RESEÑA
# =====================================================================
class Resena(models.Model):
    """
    Calificación (1 a 5 estrellas) y comentario de una canción (tabla 'resena').
    Solo puede reseñar quien compró la canción, y una sola vez (puede editarla).
    """

    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='resenas')
    cancion = models.ForeignKey(Cancion, on_delete=models.CASCADE, related_name='resenas',
                                verbose_name='canción')
    calificacion = models.PositiveSmallIntegerField(
        'calificación', validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comentario = models.TextField(max_length=500, blank=True)
    fecha = models.DateTimeField(auto_now=True)    # auto_now: se actualiza en cada edición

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
        """Regla de negocio: solo reseña quien compró la canción."""
        if self.usuario_id and self.cancion_id:
            if not Cancion.objects.compradas_por(self.usuario).filter(pk=self.cancion_id).exists():
                raise ValidationError('Solo puedes reseñar canciones que compraste.')
