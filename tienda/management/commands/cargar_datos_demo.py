"""
Carga los datos de prueba de la tienda:
    py manage.py cargar_datos_demo                 # todo
    py manage.py cargar_datos_demo --sin-audio     # sin generar audios
    py manage.py cargar_datos_demo --sin-ventas    # sin ventas de ejemplo
    py manage.py cargar_datos_demo --sin-internet  # sin el techno de iTunes

Crea canciones, audios de prueba, los usuarios admin (Admin12345) y cliente,
ana, luis y sofia (Cliente12345), ventas de 6 meses, cupones, reseñas y
favoritos. Se puede correr varias veces sin repetir nada.
Las contraseñas son solo para probar en local.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone

from tienda.audio_demo import generar_wav
from tienda.models import Cancion, Cupon, DetallePedido, Favorito, Pedido, Playlist, Resena

# (título, artista, álbum, género, precio, minutos, segundos, año)
CANCIONES = [
    ('Levels', 'Avicii', 'Levels', 'Progressive House', 3500, 3, 19, 2011),
    ('Wake Me Up', 'Avicii', 'True', 'Progressive House', 4500, 4, 7, 2013),
    ('Strobe', 'deadmau5', 'For Lack of a Better Name', 'Progressive House', 4500, 10, 37, 2009),
    ('Ghosts n Stuff', 'deadmau5', 'For Lack of a Better Name', 'Electro House', 3800, 5, 28, 2008),
    ('One More Time', 'Daft Punk', 'Discovery', 'French House', 5000, 5, 20, 2000),
    ('Around the World', 'Daft Punk', 'Homework', 'French House', 4200, 7, 9, 1997),
    ('Clarity', 'Zedd', 'Clarity', 'Electro House', 4000, 4, 31, 2012),
    ('Animals', 'Martin Garrix', 'Animals', 'Big Room', 3500, 5, 3, 2013),
    ('Titanium', 'David Guetta', 'Nothing but the Beat', 'Dance Pop', 4000, 4, 5, 2011),
    ('Opus', 'Eric Prydz', 'Opus', 'Progressive House', 5500, 9, 3, 2016),
    ('Midnight City', 'M83', 'Hurry Up, We\'re Dreaming', 'Synthpop', 3900, 4, 3, 2011),
    ('Scary Monsters and Nice Sprites', 'Skrillex', 'Scary Monsters and Nice Sprites', 'Dubstep', 3700, 4, 3, 2010),
    ('Sandstorm', 'Darude', 'Before the Storm', 'Trance', 3000, 3, 45, 1999),
    ('Adagio for Strings', 'Tiësto', 'Just Be', 'Trance', 4100, 9, 34, 2004),
    ('Language', 'Porter Robinson', 'Language', 'Progressive House', 3600, 6, 6, 2012),
    ('Faded', 'Alan Walker', 'Different World', 'Electro House', 3300, 3, 32, 2015),
    ('Latch', 'Disclosure', 'Settle', 'UK Garage', 4300, 4, 15, 2012),
    ('Cola', 'CamelPhat', 'Cola', 'Tech House', 3800, 4, 0, 2017),
    ('Losing It', 'Fisher', 'Losing It', 'Tech House', 4600, 4, 6, 2018),
    ('Innerbloom', 'RÜFÜS DU SOL', 'Bloom', 'Deep House', 5200, 9, 38, 2015),
]

CLAVE_DEMO_CLIENTES = 'Cliente12345'


class Command(BaseCommand):
    help = 'Carga canciones, audios, usuarios y ventas de demostración para ElectroX.'

    def add_arguments(self, parser):
        # Opciones del comando
        parser.add_argument('--sin-audio', action='store_true', help='No generar archivos de audio.')
        parser.add_argument('--sin-ventas', action='store_true', help='No crear ventas de ejemplo.')
        parser.add_argument('--sin-internet', action='store_true', help='No cargar el techno real desde iTunes.')

    def handle(self, *args, **opciones):
        canciones = self.crear_canciones()
        if not opciones['sin_audio']:
            self.generar_audios(canciones)
        self.crear_usuarios()
        if not opciones['sin_ventas']:
            self.crear_ventas(canciones)
        if not opciones['sin_internet']:
            # Llamo al comando cargar_techno
            call_command('cargar_techno', stdout=self.stdout)
            if not opciones['sin_ventas']:
                self.crear_ventas_techno()
        self.crear_cupones()
        self.crear_resenas_y_favoritos()
        self.stdout.write(self.style.SUCCESS('Datos de demostración listos.'))

    def crear_canciones(self):
        canciones, nuevas = [], 0
        for titulo, artista, album, genero, precio, minutos, segundos, anio in CANCIONES:
            # Si no existe la crea
            cancion, creada = Cancion.objects.get_or_create(
                titulo=titulo,
                artista=artista,
                defaults={
                    'album': album,
                    'genero': genero,
                    'precio': Decimal(precio),
                    'duracion': timedelta(minutes=minutos, seconds=segundos),
                    'fecha_lanzamiento': date(anio, 1, 1),
                },
            )
            canciones.append(cancion)
            nuevas += creada
        self.stdout.write(f'Canciones nuevas: {nuevas} (total en la tienda: {Cancion.objects.count()})')
        return canciones

    def generar_audios(self, canciones):
        """Genera audio para las canciones que no tienen."""
        pendientes = [c for c in canciones if not c.muestra or not c.archivo]
        for numero, cancion in enumerate(pendientes, start=1):
            self.stdout.write(f'  Generando audio {numero}/{len(pendientes)}: {cancion.titulo}...')
            nombre = f'cancion_{cancion.id}.wav'
            # save=False para guardar la canción una sola vez al final
            if not cancion.muestra:
                cancion.muestra.save(nombre, ContentFile(generar_wav(cancion.id, 12)), save=False)
            if not cancion.archivo:
                cancion.archivo.save(nombre, ContentFile(generar_wav(cancion.id, 30)), save=False)
            cancion.save()
        self.stdout.write(f'Audios generados: {len(pendientes)}')

    def crear_usuarios(self):
        if not User.objects.filter(username='admin').exists():
            User.objects.create_superuser('admin', 'admin@electrox.com', 'Admin12345', first_name='Administrador')
            self.stdout.write(self.style.SUCCESS('Administrador creado -> admin / Admin12345'))
        if not User.objects.filter(username='cliente').exists():
            User.objects.create_user('cliente', 'cliente@electrox.com', CLAVE_DEMO_CLIENTES, first_name='Cliente')
            self.stdout.write(self.style.SUCCESS(f'Cliente creado -> cliente / {CLAVE_DEMO_CLIENTES}'))

    def crear_ventas(self, canciones):
        """Ventas de los últimos 6 meses (si no hay ventas)."""
        if Pedido.objects.filter(estado=Pedido.Estado.PAGADO).exists():
            self.stdout.write('Ya existen ventas; no se crean ventas de ejemplo.')
            return

        compradores = []
        for usuario, nombre in [('ana', 'Ana'), ('luis', 'Luis'), ('sofia', 'Sofía')]:
            cliente, creado = User.objects.get_or_create(
                username=usuario, defaults={'first_name': nombre, 'email': f'{usuario}@correo.com'}
            )
            if creado:
                cliente.set_password(CLAVE_DEMO_CLIENTES)
                cliente.save()
            compradores.append(cliente)

        # (cliente, hace cuántos meses, canciones)
        plan = [
            (0, 5, [0, 4]), (1, 4, [0, 6, 12]), (2, 4, [4]), (0, 3, [1, 9]),
            (1, 2, [4, 7, 15]), (2, 2, [0, 1, 18]), (0, 1, [6, 13]), (1, 1, [9, 19]),
            (2, 0, [6, 7, 9]), (0, 0, [15, 16]),
        ]
        ahora = timezone.now()
        for indice, meses_atras, posiciones in plan:
            pedido = Pedido.objects.create(usuario=compradores[indice])
            for posicion in posiciones:
                DetallePedido.objects.create(pedido=pedido, cancion=canciones[posicion])
            pedido.pagar()
            # La fecha se cambia después porque auto_now_add no deja ponerla
            Pedido.objects.filter(pk=pedido.pk).update(fecha_pedido=ahora - timedelta(days=30 * meses_atras + 2))

        # Compra y playlist para el usuario cliente
        cliente = User.objects.get(username='cliente')
        pedido = Pedido.objects.create(usuario=cliente)
        for posicion in (0, 4, 6):
            DetallePedido.objects.create(pedido=pedido, cancion=canciones[posicion])
        pedido.pagar()
        playlist, _ = Playlist.objects.get_or_create(
            usuario=cliente, nombre='Para entrenar', defaults={'descripcion': 'Energía para el gimnasio'}
        )
        playlist.canciones.add(canciones[0], canciones[6])

        self.stdout.write(self.style.SUCCESS(f'Ventas de ejemplo creadas: {len(plan) + 1} pedidos pagados.'))

    def crear_ventas_techno(self):
        """Compras de techno para que salgan en Más vendidas."""
        techno = list(Cancion.objects.filter(genero='Techno', muestra_url__gt='').order_by('id'))
        if len(techno) < 6 or DetallePedido.objects.filter(cancion__genero='Techno', pedido__estado=Pedido.Estado.PAGADO).exists():
            return
        cupon, _ = Cupon.objects.get_or_create(codigo='ELECTRO10', defaults={'porcentaje': 10, 'descripcion': '10 % en toda la tienda'})
        ahora = timezone.now()
        plan = [('ana', [0, 1, 2], None, 1), ('luis', [0, 3], cupon, 0), ('sofia', [1, 4, 5], None, 0), ('cliente', [0, 6], None, 0)]
        for usuario, posiciones, cupon_pedido, meses_atras in plan:
            pedido = Pedido.objects.create(usuario=User.objects.get(username=usuario), cupon=cupon_pedido)
            for posicion in posiciones:
                DetallePedido.objects.create(pedido=pedido, cancion=techno[posicion])
            pedido.pagar()
            Pedido.objects.filter(pk=pedido.pk).update(fecha_pedido=ahora - timedelta(days=30 * meses_atras + 1))
        self.stdout.write(self.style.SUCCESS(f'Ventas de techno creadas: {len(plan)} pedidos.'))

    def crear_cupones(self):
        hoy = timezone.localdate()
        cupones = [
            ('ELECTRO10', 10, '10 % en toda la tienda', None, None),
            ('TECHNO20', 20, 'Lanzamiento de la colección Techno', hoy + timedelta(days=60), 50),
            ('BIENVENIDA15', 15, 'Descuento de bienvenida para clientes nuevos', None, 100),
            ('VENCIDO5', 5, 'Cupón vencido (para probar el rechazo)', hoy - timedelta(days=1), None),
        ]
        for codigo, porcentaje, descripcion, fin, usos in cupones:
            Cupon.objects.get_or_create(codigo=codigo, defaults={
                'porcentaje': porcentaje, 'descripcion': descripcion, 'fecha_fin': fin, 'usos_maximos': usos,
            })
        self.stdout.write(f'Cupones disponibles: {", ".join(Cupon.objects.values_list("codigo", flat=True))}')

    def crear_resenas_y_favoritos(self):
        """Reseñas y favoritos de ejemplo."""
        comentarios = [
            (5, '¡Un clásico! No me canso de escucharla.'),
            (4, 'Muy buena energía, ideal para entrenar.'),
            (5, 'La mejor canción para empezar el fin de semana.'),
            (3, 'Buena, aunque prefiero sus temas más recientes.'),
            (4, 'Excelente producción, suena increíble con audífonos.'),
        ]
        if not Resena.objects.exists():
            creadas = 0
            for numero, usuario in enumerate(User.objects.filter(username__in=['ana', 'luis', 'sofia', 'cliente'])):
                for indice, cancion in enumerate(Cancion.objects.compradas_por(usuario).order_by('id')[:4]):
                    calificacion, texto = comentarios[(numero + indice) % len(comentarios)]
                    Resena.objects.create(usuario=usuario, cancion=cancion, calificacion=calificacion, comentario=texto)
                    creadas += 1
            self.stdout.write(f'Reseñas creadas: {creadas}')

        cliente = User.objects.filter(username='cliente').first()
        if cliente and not cliente.favoritos.exists():
            compradas = Cancion.objects.compradas_por(cliente).values_list('id', flat=True)
            for cancion in Cancion.objects.disponibles().exclude(id__in=compradas).filter(destacada=True)[:3]:
                Favorito.objects.get_or_create(usuario=cliente, cancion=cancion)
            self.stdout.write('Favoritos de ejemplo creados para cliente.')
