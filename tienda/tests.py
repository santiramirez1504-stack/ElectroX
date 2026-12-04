import os
import re
import shutil
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
from urllib.request import urlopen

from django.conf import settings
from django.contrib.auth.models import User
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.servers.basehttp import ThreadedWSGIServer
from django.db import connection
from django.test import LiveServerTestCase, TestCase, override_settings
from django.test.testcases import LiveServerThread
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from .models import Cancion, Cupon, DetallePedido, Favorito, Pedido, Playlist, Resena


class CP007CatalogoDeCancionesTest(TestCase):
    """CP-007 | RF-03 Catálogo: mostrar las canciones disponibles ordenadas."""

    def crear_cancion(self, titulo, artista, disponible=True):
        return Cancion.objects.create(
            titulo=titulo,
            artista=artista,
            album='Álbum de prueba',
            genero='Electrónica',
            precio=Decimal('3500.00'),
            duracion=timedelta(minutes=4),
            fecha_lanzamiento=date(2020, 1, 1),
            disponible=disponible,
        )

    def test_cp007_catalogo_muestra_disponibles_ordenadas(self):
        """CP-007: el catálogo muestra solo canciones disponibles, ordenadas por artista y título"""
        self.crear_cancion('Titanium', 'David Guetta')
        self.crear_cancion('Levels', 'Avicii')
        self.crear_cancion('Animals', 'Martin Garrix')
        self.crear_cancion('Wake Me Up', 'Avicii')
        self.crear_cancion('Cancion Retirada', 'Daft Punk', disponible=False)

        respuesta = self.client.get(reverse('lista_canciones'))

        # 1. La página responde 200 sin necesidad de iniciar sesión
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, 'tienda/lista_canciones.html')

        # 2. Solo aparecen las 4 canciones disponibles
        canciones = list(respuesta.context['canciones'])
        self.assertEqual(len(canciones), 4)
        self.assertNotContains(respuesta, 'Cancion Retirada')

        # 3. Orden por artista y luego por título
        orden = [(c.artista, c.titulo) for c in canciones]
        self.assertEqual(orden, [
            ('Avicii', 'Levels'),
            ('Avicii', 'Wake Me Up'),
            ('David Guetta', 'Titanium'),
            ('Martin Garrix', 'Animals'),
        ])

        # 4. Se muestran título, artista, álbum, precio y el enlace de compra
        self.assertContains(respuesta, 'Levels')
        self.assertContains(respuesta, 'Avicii')
        self.assertContains(respuesta, 'Álbum de prueba')
        self.assertContains(respuesta, '$3.500')
        self.assertContains(respuesta, 'Agregar al carrito', count=4)

        print(
            f'\n  [CP-007] Catálogo: {len(canciones)} canciones visibles | '
            f'orden={[c.titulo for c in canciones]} | ocultas=1'
        )

    def test_cp007_catalogo_vacio(self):
        """CP-007: sin canciones disponibles se muestra el mensaje de catálogo vacío"""
        self.crear_cancion('Cancion Retirada', 'Daft Punk', disponible=False)

        respuesta = self.client.get(reverse('lista_canciones'))

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'No hay canciones disponibles todavía.')
        self.assertNotContains(respuesta, 'Agregar al carrito')

        print('\n  [CP-007] Catálogo vacío: se muestra "No hay canciones disponibles todavía."')


class CP009AgregarCancionAlCarritoTest(TestCase):
    """CP-009 | RF-05 Carrito: agregar una canción disponible al pedido (carrito)."""

    def setUp(self):
        self.usuario = User.objects.create_user(username='prueba', password='Clave12345')
        self.cancion = Cancion.objects.create(
            titulo='Strobe',
            artista='deadmau5',
            album='For Lack of a Better Name',
            genero='Progressive House',
            precio=Decimal('4500.00'),
            duracion=timedelta(minutes=10, seconds=37),
            fecha_lanzamiento=date(2009, 9, 22),
            disponible=True,
        )
        self.client.login(username='prueba', password='Clave12345')

    def test_cp009_agregar_cancion_disponible_al_carrito(self):
        """CP-009: la canción se agrega al pedido PENDIENTE y el total se actualiza"""
        respuesta = self.client.post(
            reverse('crear_pedido', args=[self.cancion.id]), follow=True
        )

        # 1. Redirige al catálogo con código 200
        self.assertRedirects(respuesta, reverse('lista_canciones'))

        # 2. Se crea un único pedido PENDIENTE para el usuario
        pedidos = Pedido.objects.filter(usuario=self.usuario, estado=Pedido.Estado.PENDIENTE)
        self.assertEqual(pedidos.count(), 1)
        pedido = pedidos.get()

        # 3. El pedido contiene la canción con su precio
        detalle = DetallePedido.objects.get(pedido=pedido)
        self.assertEqual(detalle.cancion, self.cancion)
        self.assertEqual(detalle.precio_unitario, Decimal('4500.00'))

        # 4. El total del pedido se recalcula
        self.assertEqual(pedido.total, Decimal('4500.00'))

        # 5. Se muestra el mensaje de confirmación
        self.assertContains(respuesta, '&quot;Strobe&quot; añadida a tu carrito.')

        print(
            f'\n  [CP-009] Pedido #{pedido.id} | estado={pedido.estado} | '
            f'canciones={pedido.detalles.count()} | total=${pedido.total}'
        )


class CP010VerPedidoTest(TestCase):
    """CP-010 | RF-05 Carrito: ver el detalle del pedido del usuario."""

    def setUp(self):
        self.usuario = User.objects.create_user(username='prueba', password='Clave12345')
        datos = dict(
            album='True',
            genero='Progressive House',
            duracion=timedelta(minutes=4),
            fecha_lanzamiento=date(2013, 9, 13),
        )
        self.levels = Cancion.objects.create(
            titulo='Levels', artista='Avicii', precio=Decimal('3500.00'), **datos
        )
        self.wake = Cancion.objects.create(
            titulo='Wake Me Up', artista='Avicii', precio=Decimal('4500.00'), **datos
        )
        self.pedido = Pedido.objects.create(usuario=self.usuario)
        DetallePedido.objects.create(pedido=self.pedido, cancion=self.levels, precio_unitario=self.levels.precio)
        DetallePedido.objects.create(pedido=self.pedido, cancion=self.wake, precio_unitario=self.wake.precio)
        self.pedido.recalcular_total()
        self.client.login(username='prueba', password='Clave12345')

    def test_cp010_ver_pedido_propio(self):
        """CP-010: el usuario ve su pedido con número, estado, canciones, precios y total"""
        respuesta = self.client.get(reverse('ver_pedido', args=[self.pedido.id]))

        # 1. La página responde 200 con la plantilla del pedido
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, 'tienda/detalle_pedido.html')

        # 2. Número y estado del pedido
        self.assertContains(respuesta, f'Pedido #{self.pedido.id}')
        self.assertContains(respuesta, 'Estado: PENDIENTE')

        # 3. Canciones, artista y precio unitario de cada una
        self.assertContains(respuesta, 'Levels')
        self.assertContains(respuesta, 'Wake Me Up')
        self.assertContains(respuesta, 'Avicii', count=2)
        self.assertContains(respuesta, '$3.500')
        self.assertContains(respuesta, '$4.500')

        # 4. Total = suma de los precios
        self.assertContains(respuesta, 'Total: $8.000')

        # 5. Enlace para volver al catálogo
        self.assertContains(respuesta, 'Volver al catálogo')

        print(
            f'\n  [CP-010] Pedido #{self.pedido.id} | estado={self.pedido.estado} | '
            f'canciones=[Levels $3500.00, Wake Me Up $4500.00] | total=${self.pedido.total}'
        )

    def test_cp010_pedido_inexistente(self):
        """CP-010: consultar un pedido que no existe devuelve 404"""
        respuesta = self.client.get(reverse('ver_pedido', args=[9999]))

        self.assertEqual(respuesta.status_code, 404)

        print('\n  [CP-010] Pedido #9999 inexistente | respuesta=404 Not Found')


class CP014SeguridadControlAccesoTest(TestCase):
    """CP-014 | RNF-02 Seguridad: rutas protegidas y contraseñas cifradas."""

    def setUp(self):
        self.ana = User.objects.create_user(username='ana', password='ClaveAna123')
        self.luis = User.objects.create_user(username='luis', password='ClaveLuis123')
        self.cancion = Cancion.objects.create(
            titulo='Clarity',
            artista='Zedd',
            album='Clarity',
            genero='Electro House',
            precio=Decimal('4000.00'),
            duracion=timedelta(minutes=4, seconds=31),
            fecha_lanzamiento=date(2012, 10, 2),
        )
        self.pedido_ana = Pedido.objects.create(usuario=self.ana)
        DetallePedido.objects.create(
            pedido=self.pedido_ana, cancion=self.cancion, precio_unitario=self.cancion.precio
        )

    def test_cp014_a_no_ver_pedido_de_otro_usuario(self):
        """CP-014 a: un usuario no puede ver el pedido de otro usuario"""
        self.client.login(username='luis', password='ClaveLuis123')

        respuesta = self.client.get(reverse('ver_pedido', args=[self.pedido_ana.id]))

        self.assertEqual(respuesta.status_code, 404)
        self.assertNotContains(respuesta, 'Clarity', status_code=404)

        print(f'\n  [CP-014 a] luis -> pedido #{self.pedido_ana.id} de ana | respuesta=404 (acceso bloqueado)')

    def test_cp014_b_contrasenas_cifradas(self):
        """CP-014 b: las contraseñas se guardan cifradas, nunca en texto plano"""
        guardada = User.objects.get(username='ana').password

        self.assertNotEqual(guardada, 'ClaveAna123')
        self.assertNotIn('ClaveAna123', guardada)
        self.assertTrue(guardada.startswith('pbkdf2_sha256$'))
        self.assertTrue(self.ana.check_password('ClaveAna123'))

        print(f'\n  [CP-014 b] contraseña de ana en la BD = {guardada[:40]}...')

    def test_cp014_c_agregar_al_carrito_sin_sesion(self):
        """CP-014 c: sin sesión, agregar al carrito debe llevar a una página de inicio de sesión"""
        url = reverse('crear_pedido', args=[self.cancion.id])

        respuesta = self.client.post(url)
        print(f'\n  [CP-014 c] sin sesión -> {respuesta.status_code} redirige a {respuesta.url}')

        # No se crea ningún pedido para un visitante anónimo
        self.assertEqual(Pedido.objects.count(), 1)

        # Debe redirigir a una página de login que exista (código 200)
        destino = self.client.get(respuesta.url)
        print(f'  [CP-014 c] página de login {respuesta.url} -> respuesta={destino.status_code}')
        self.assertRedirects(respuesta, f'/accounts/login/?next={url}')
        self.assertEqual(destino.status_code, 200)
        self.assertContains(destino, 'Iniciar sesión')


class CP015PanelAdministracionTest(TestCase):
    """CP-015 | RF-09 Panel de administración: acceso y gestión del catálogo y pedidos."""

    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='admin', email='admin@electrox.com', password='Admin12345'
        )
        self.cliente = User.objects.create_user(username='cliente', password='Cliente12345')

    def datos_cancion(self, **cambios):
        datos = {
            'titulo': 'One More Time',
            'artista': 'Daft Punk',
            'album': 'Discovery',
            'genero': 'French House',
            'precio': '5000.00',
            'duracion': '00:05:20',
            'fecha_lanzamiento': '2000-11-13',
            'disponible': 'on',
        }
        datos.update(cambios)
        return datos

    def test_cp015_a_visitante_sin_sesion_es_enviado_al_login(self):
        """CP-015 a: un visitante sin sesión no entra al panel y es enviado al login del admin"""
        respuesta = self.client.get('/admin/')

        self.assertRedirects(respuesta, '/admin/login/?next=/admin/')

        print(f'\n  [CP-015 a] visitante -> /admin/ | {respuesta.status_code} redirige a {respuesta.url}')

    def test_cp015_b_cliente_sin_permisos_es_rechazado(self):
        """CP-015 b: un cliente sin permisos de administrador no puede entrar al panel"""
        self.client.login(username='cliente', password='Cliente12345')

        respuesta = self.client.get('/admin/')
        self.assertRedirects(respuesta, '/admin/login/?next=/admin/')

        respuesta = self.client.get(reverse('admin:tienda_cancion_changelist'))
        self.assertEqual(respuesta.status_code, 302)

        print(f'\n  [CP-015 b] cliente (no staff) -> /admin/ | {respuesta.status_code} rechazado, redirige al login')

    def test_cp015_c_admin_crea_edita_y_elimina_cancion(self):
        """CP-015 c: el administrador crea, edita y elimina una canción desde el panel"""
        self.client.login(username='admin', password='Admin12345')

        # Entrar al panel
        respuesta = self.client.get('/admin/')
        self.assertEqual(respuesta.status_code, 200)

        # Crear
        respuesta = self.client.post(reverse('admin:tienda_cancion_add'), self.datos_cancion())
        self.assertEqual(respuesta.status_code, 302)
        cancion = Cancion.objects.get(titulo='One More Time')
        self.assertEqual(cancion.precio, Decimal('5000.00'))
        print(f'\n  [CP-015 c] CREAR    -> canción #{cancion.id} "{cancion.titulo}" ${cancion.precio}')

        # Editar
        respuesta = self.client.post(
            reverse('admin:tienda_cancion_change', args=[cancion.id]),
            self.datos_cancion(precio='5500.00'),
        )
        self.assertEqual(respuesta.status_code, 302)
        cancion.refresh_from_db()
        self.assertEqual(cancion.precio, Decimal('5500.00'))
        print(f'  [CP-015 c] EDITAR   -> canción #{cancion.id} precio ${cancion.precio}')

        # Eliminar
        respuesta = self.client.post(
            reverse('admin:tienda_cancion_delete', args=[cancion.id]), {'post': 'yes'}
        )
        self.assertEqual(respuesta.status_code, 302)
        self.assertFalse(Cancion.objects.filter(id=cancion.id).exists())
        print(f'  [CP-015 c] ELIMINAR -> canción #{cancion.id} ya no existe')

    def test_cp015_d_admin_cambia_estado_de_pedido(self):
        """CP-015 d: el administrador cambia el estado de un pedido de PENDIENTE a PAGADO"""
        pedido = Pedido.objects.create(usuario=self.cliente, total=Decimal('5000.00'))
        self.client.login(username='admin', password='Admin12345')

        respuesta = self.client.post(
            reverse('admin:tienda_pedido_change', args=[pedido.id]),
            {
                'estado': 'PAGADO',
                # El formulario del pedido ahora incluye la tabla de sus canciones
                # (inline); Django exige estos datos de control del formset.
                'detalles-TOTAL_FORMS': '0', 'detalles-INITIAL_FORMS': '0',
                'detalles-MIN_NUM_FORMS': '0', 'detalles-MAX_NUM_FORMS': '1000',
            },
        )

        self.assertEqual(respuesta.status_code, 302)
        pedido.refresh_from_db()
        self.assertEqual(pedido.estado, Pedido.Estado.PAGADO)

        print(f'\n  [CP-015 d] pedido #{pedido.id} de cliente | PENDIENTE -> {pedido.estado}')


class ServidorConColaAmplia(ThreadedWSGIServer):
    # runserver solo admite 10 conexiones en cola; un servidor de producción admite muchas más
    request_queue_size = 128


class HiloServidorConColaAmplia(LiveServerThread):
    server_class = ServidorConColaAmplia


class CP020RendimientoCatalogoTest(LiveServerTestCase):
    """CP-020 | RNF-01 Rendimiento: el catálogo responde en menos de 3 segundos."""

    server_thread_class = HiloServidorConColaAmplia
    TOTAL_CANCIONES = 1000
    USUARIOS_SIMULTANEOS = 100
    LIMITE_SEGUNDOS = 3

    def setUp(self):
        Cancion.objects.bulk_create([
            Cancion(
                titulo=f'Cancion {i:04d}',
                artista=f'Artista {i % 50:02d}',
                album=f'Album {i % 100:03d}',
                genero='Electrónica',
                precio=Decimal('3500.00'),
                duracion=timedelta(minutes=4),
                fecha_lanzamiento=date(2020, 1, 1),
            )
            for i in range(self.TOTAL_CANCIONES)
        ])

    def test_cp020_a_un_usuario_con_1000_canciones(self):
        """CP-020 a: con 1000 canciones el catálogo carga en menos de 3 s y con pocas consultas"""
        with CaptureQueriesContext(connection) as consultas:
            inicio = time.perf_counter()
            respuesta = self.client.get(reverse('lista_canciones'))
            segundos = time.perf_counter() - inicio

        self.assertEqual(respuesta.status_code, 200)
        # Tras corregir NC-002 el catálogo está paginado: se envía solo una
        # página (12 canciones), pero el total de resultados sigue siendo 1000.
        self.assertEqual(len(respuesta.context['canciones']), settings.CANCIONES_POR_PAGINA)
        self.assertEqual(respuesta.context['total_resultados'], self.TOTAL_CANCIONES)
        self.assertLess(segundos, self.LIMITE_SEGUNDOS)
        # 4 consultas pequeñas: contar resultados, traer la página, calcular
        # estrellas/ventas SOLO de esas 12 canciones y listar géneros
        self.assertLessEqual(len(consultas), 4)

        print(
            f'\n  [CP-020 a] 1 usuario | {self.TOTAL_CANCIONES} canciones | '
            f'tiempo={segundos:.3f} s | consultas SQL={len(consultas)} | '
            f'tamaño={len(respuesta.content) / 1024:.0f} KB'
        )

    def test_cp020_b_100_usuarios_simultaneos(self):
        """CP-020 b: con 100 usuarios simultáneos cada carga del catálogo tarda menos de 3 s"""
        url = f'{self.live_server_url}{reverse("lista_canciones")}'

        def visitar(_):
            inicio = time.perf_counter()
            with urlopen(url, timeout=30) as respuesta:
                respuesta.read()
                codigo = respuesta.status
            return codigo, time.perf_counter() - inicio

        inicio_total = time.perf_counter()
        with ThreadPoolExecutor(max_workers=self.USUARIOS_SIMULTANEOS) as ejecutor:
            resultados = list(ejecutor.map(visitar, range(self.USUARIOS_SIMULTANEOS)))
        total = time.perf_counter() - inicio_total

        codigos = [codigo for codigo, _ in resultados]
        tiempos = sorted(segundos for _, segundos in resultados)
        promedio = sum(tiempos) / len(tiempos)
        p95 = tiempos[int(len(tiempos) * 0.95) - 1]

        print(
            f'\n  [CP-020 b] {self.USUARIOS_SIMULTANEOS} usuarios simultáneos | '
            f'respuestas 200={codigos.count(200)}/{len(codigos)}\n'
            f'  [CP-020 b] tiempo mínimo={tiempos[0]:.3f} s | promedio={promedio:.3f} s | '
            f'p95={p95:.3f} s | máximo={tiempos[-1]:.3f} s | duración total={total:.2f} s'
        )

        self.assertEqual(codigos.count(200), self.USUARIOS_SIMULTANEOS)
        self.assertLess(tiempos[-1], self.LIMITE_SEGUNDOS)


# =====================================================================
# PRUEBAS DE LAS FUNCIONES NUEVAS (registro, login, búsqueda, carrito
# completo y biblioteca). Asígnales el número de caso (CP-xxx) que les
# corresponda en tu plan de pruebas.
# =====================================================================
def crear_cancion_prueba(titulo, artista, genero='House', precio='4000.00', disponible=True):
    """Ayuda para crear canciones en las pruebas sin repetir todos los campos."""
    return Cancion.objects.create(
        titulo=titulo, artista=artista, album='Álbum', genero=genero,
        precio=Decimal(precio), duracion=timedelta(minutes=4),
        fecha_lanzamiento=date(2020, 1, 1), disponible=disponible,
    )


class RegistroDeUsuarioTest(TestCase):
    """CP-001/CP-002 | RF-01 Registro: un visitante crea su cuenta y queda con la sesión iniciada."""

    def datos(self, **cambios):
        datos = {
            'username': 'maria', 'first_name': 'María', 'email': 'maria@correo.com',
            'password1': 'ClaveSegura2026', 'password2': 'ClaveSegura2026',
        }
        datos.update(cambios)
        return datos

    def test_registro_exitoso(self):
        """CP-001: registro exitoso de un cliente nuevo"""
        respuesta = self.client.post(reverse('registro'), self.datos(), follow=True)

        self.assertRedirects(respuesta, reverse('inicio'))
        usuario = User.objects.get(username='maria')
        self.assertTrue(usuario.check_password('ClaveSegura2026'))
        self.assertTrue(respuesta.context['user'].is_authenticated)
        self.assertContains(respuesta, '¡Bienvenido a ElectroX, María!')
        print(f'\n  [Registro] usuario "{usuario.username}" creado y con sesión iniciada')

    def test_registro_con_datos_invalidos(self):
        """CP-002: registro rechazado con correo repetido y contraseñas distintas"""
        User.objects.create_user('otro', 'maria@correo.com', 'Otra12345!')
        respuesta = self.client.post(reverse('registro'), self.datos(password2='Diferente2026'))

        self.assertEqual(respuesta.status_code, 200)   # Se queda en el formulario
        self.assertFalse(User.objects.filter(username='maria').exists())
        self.assertContains(respuesta, 'Ya existe una cuenta con este correo.')
        print('\n  [Registro] correo repetido y contraseñas distintas -> rechazado con mensajes')


class InicioYCierreDeSesionTest(TestCase):
    """CP-004/CP-005 | RF-02 Login: iniciar sesión con datos correctos/incorrectos y cerrar sesión."""

    def setUp(self):
        User.objects.create_user('cliente', password='Cliente12345')

    def test_login_correcto_y_logout(self):
        """CP-004: inicio y cierre de sesión con datos correctos"""
        respuesta = self.client.post(reverse('login'), {'username': 'cliente', 'password': 'Cliente12345'})
        self.assertRedirects(respuesta, reverse('inicio'))
        self.assertIn('_auth_user_id', self.client.session)

        respuesta = self.client.post(reverse('logout'))
        self.assertRedirects(respuesta, reverse('inicio'))
        self.assertNotIn('_auth_user_id', self.client.session)
        print('\n  [Login] credenciales correctas -> inicio | logout -> sesión cerrada')

    def test_login_incorrecto(self):
        """CP-005: inicio de sesión con contraseña incorrecta"""
        respuesta = self.client.post(reverse('login'), {'username': 'cliente', 'password': 'mala'})
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Usuario o contraseña incorrectos')
        self.assertNotIn('_auth_user_id', self.client.session)
        print('\n  [Login] contraseña incorrecta -> mensaje de error, sin sesión')


class BusquedaYFiltroTest(TestCase):
    """CP-008 | RF-03 Búsqueda: buscar por texto y filtrar por género."""

    def setUp(self):
        crear_cancion_prueba('Levels', 'Avicii', genero='Progressive House')
        crear_cancion_prueba('Clarity', 'Zedd', genero='Electro House')
        crear_cancion_prueba('Opus', 'Eric Prydz', genero='Progressive House')

    def test_buscar_por_artista(self):
        """CP-008 a: buscar canciones por artista"""
        respuesta = self.client.get(reverse('lista_canciones'), {'q': 'avicii'})
        titulos = [c.titulo for c in respuesta.context['canciones']]
        self.assertEqual(titulos, ['Levels'])
        print(f'\n  [Búsqueda] q="avicii" -> {titulos}')

    def test_filtrar_por_genero(self):
        """CP-008 b: filtrar el catálogo por género"""
        respuesta = self.client.get(reverse('lista_canciones'), {'genero': 'Progressive House'})
        titulos = sorted(c.titulo for c in respuesta.context['canciones'])
        self.assertEqual(titulos, ['Levels', 'Opus'])
        print(f'\n  [Búsqueda] género="Progressive House" -> {titulos}')

    def test_busqueda_sin_resultados(self):
        """CP-008 c: búsqueda sin resultados muestra el mensaje"""
        respuesta = self.client.get(reverse('lista_canciones'), {'q': 'zzzz'})
        self.assertContains(respuesta, 'No encontramos canciones con esos filtros.')
        print('\n  [Búsqueda] q="zzzz" -> mensaje de sin resultados')


class CarritoCompletoTest(TestCase):
    """CP-009 a CP-011 | RF-05/RF-06 Carrito: ver, quitar, pagar y ver la biblioteca."""

    def setUp(self):
        self.usuario = User.objects.create_user('cliente', password='Cliente12345')
        self.levels = crear_cancion_prueba('Levels', 'Avicii', precio='3500.00')
        self.clarity = crear_cancion_prueba('Clarity', 'Zedd', precio='4000.00')
        self.client.login(username='cliente', password='Cliente12345')
        for cancion in (self.levels, self.clarity):
            self.client.post(reverse('crear_pedido', args=[cancion.id]))
        self.carrito = Pedido.objects.get(usuario=self.usuario, estado=Pedido.Estado.PENDIENTE)

    def test_ver_carrito(self):
        """CP-010 c: ver el carrito con sus canciones y el total"""
        respuesta = self.client.get(reverse('ver_carrito'))
        self.assertContains(respuesta, 'Levels')
        self.assertContains(respuesta, 'Clarity')
        self.assertContains(respuesta, '$7.500')
        print(f'\n  [Carrito] 2 canciones | total={self.carrito.total}')

    def test_no_agregar_dos_veces(self):
        """CP-009 b: una canción no se agrega dos veces al carrito"""
        respuesta = self.client.post(reverse('crear_pedido', args=[self.levels.id]), follow=True)
        self.assertEqual(self.carrito.detalles.count(), 2)
        self.assertContains(respuesta, 'ya está en tu carrito')
        print('\n  [Carrito] agregar repetida -> no se duplica')

    def test_quitar_del_carrito(self):
        """CP-010 d: quitar una canción del carrito recalcula el total"""
        detalle = self.carrito.detalles.get(cancion=self.levels)
        self.client.post(reverse('quitar_del_carrito', args=[detalle.id]))
        self.carrito.refresh_from_db()
        self.assertEqual(self.carrito.detalles.count(), 1)
        self.assertEqual(self.carrito.total, Decimal('4000.00'))
        print(f'\n  [Carrito] quitar Levels -> total={self.carrito.total}')

    def test_pagar_y_biblioteca(self):
        """CP-011 a: pagar el carrito, las canciones pasan a la biblioteca y no se recompran"""
        respuesta = self.client.post(reverse('pagar_carrito'), follow=True)
        self.carrito.refresh_from_db()
        self.assertEqual(self.carrito.estado, Pedido.Estado.PAGADO)
        self.assertRedirects(respuesta, reverse('ver_pedido', args=[self.carrito.id]))
        self.assertContains(respuesta, 'Pago exitoso')

        biblioteca = self.client.get(reverse('biblioteca'))
        self.assertEqual(len(biblioteca.context['canciones']), 2)

        # Una canción comprada no se puede volver a comprar
        respuesta = self.client.post(reverse('crear_pedido', args=[self.levels.id]), follow=True)
        self.assertContains(respuesta, 'Ya compraste')
        print(f'\n  [Pago] pedido #{self.carrito.id} -> PAGADO | biblioteca=2 canciones | recompra bloqueada')

    def test_no_pagar_con_cancion_retirada(self):
        """CP-011 b: no se paga un carrito con una canción retirada"""
        self.clarity.disponible = False
        self.clarity.save()
        respuesta = self.client.post(reverse('pagar_carrito'), follow=True)
        self.carrito.refresh_from_db()
        self.assertEqual(self.carrito.estado, Pedido.Estado.PENDIENTE)
        self.assertContains(respuesta, 'ya no están disponibles')
        print('\n  [Pago] canción retirada en el carrito -> pago rechazado')

    def test_agregar_con_get_no_permitido(self):
        """CP-009 c: agregar al carrito solo se permite por POST (protección CSRF)"""
        respuesta = self.client.get(reverse('crear_pedido', args=[self.levels.id]))
        self.assertEqual(respuesta.status_code, 405)
        print('\n  [Seguridad] agregar al carrito con GET -> 405 (solo POST con CSRF)')

    def test_vaciar_carrito(self):
        """CP-010 e: vaciar el carrito"""
        self.client.post(reverse('vaciar_carrito'))
        self.carrito.refresh_from_db()
        self.assertEqual(self.carrito.detalles.count(), 0)
        self.assertEqual(self.carrito.total, Decimal('0'))
        print('\n  [Carrito] vaciar -> 0 canciones, total $0')


# Carpeta temporal para los archivos que se suben durante las pruebas;
# se borra al terminar (ver tearDownClass).
CARPETA_PRUEBAS = tempfile.mkdtemp(prefix='electrox_pruebas_')


@override_settings(
    MEDIA_ROOT=os.path.join(CARPETA_PRUEBAS, 'media'),
    ARCHIVOS_PRIVADOS_ROOT=os.path.join(CARPETA_PRUEBAS, 'privado'),
)
class MultimediaTest(TestCase):
    """CP-012/CP-013 | RF-07 Streaming: muestra pública, canción completa solo para quien la compró."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(CARPETA_PRUEBAS, ignore_errors=True)

    def setUp(self):
        self.cancion = crear_cancion_prueba('Levels', 'Avicii')
        self.cancion.muestra = SimpleUploadedFile('muestra.wav', b'RIFF-muestra', content_type='audio/wav')
        self.cancion.archivo = SimpleUploadedFile('completa.wav', b'RIFF-completa', content_type='audio/wav')
        self.cancion.save()
        self.dueno = User.objects.create_user('dueno', password='Clave12345')
        self.otro = User.objects.create_user('otro', password='Clave12345')
        pedido = Pedido.objects.create(usuario=self.dueno)
        DetallePedido.objects.create(pedido=pedido, cancion=self.cancion)
        pedido.pagar()

    def test_archivo_completo_esta_en_carpeta_privada(self):
        """CP-013 b: la canción completa está en la carpeta privada"""
        ruta = self.cancion.archivo.path
        self.assertTrue(ruta.startswith(os.path.join(CARPETA_PRUEBAS, 'privado')))
        # Su "URL" es una ruta solo para administradores, no un archivo de /media/
        url = self.cancion.archivo.url
        self.assertTrue(url.startswith('/panel/archivo/'))
        self.client.login(username='dueno', password='Clave12345')
        self.assertEqual(self.client.get(url).status_code, 302)     # Cliente -> login del admin
        User.objects.create_superuser('admin', 'a@a.com', 'Admin12345')
        self.client.login(username='admin', password='Admin12345')
        self.assertEqual(self.client.get(url).status_code, 200)     # Administrador -> lo escucha
        # Intento de salir de la carpeta privada -> bloqueado
        self.assertNotEqual(self.client.get('/panel/archivo/../../ElectroX/settings.py').status_code, 200)
        print(f'\n  [Streaming] canción completa fuera de /media/ | cliente 302 | admin 200 | ruta "../" bloqueada')

    def test_ficha_muestra_reproductor_de_muestra(self):
        """CP-021 a: la ficha muestra la muestra pública y no la canción completa"""
        respuesta = self.client.get(reverse('detalle_cancion', args=[self.cancion.id]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, self.cancion.muestra.url)
        self.assertNotContains(respuesta, reverse('escuchar_cancion', args=[self.cancion.id]))
        print('\n  [Streaming] visitante ve la ficha con la muestra, no la canción completa')

    def test_dueno_escucha_y_descarga(self):
        """CP-013 a: el comprador escucha y descarga su canción"""
        self.client.login(username='dueno', password='Clave12345')
        escuchar = self.client.get(reverse('escuchar_cancion', args=[self.cancion.id]))
        descargar = self.client.get(reverse('descargar_cancion', args=[self.cancion.id]))
        self.assertEqual(escuchar.status_code, 200)
        self.assertEqual(b''.join(escuchar.streaming_content), b'RIFF-completa')
        self.assertIn('attachment', descargar['Content-Disposition'])
        self.assertIn('Avicii - Levels.wav', descargar['Content-Disposition'])
        print(f'\n  [Streaming] dueño -> escuchar 200 | descargar: {descargar["Content-Disposition"]}')

    def test_quien_no_compro_no_puede_descargar(self):
        """CP-012: descarga de una canción no comprada"""
        self.client.login(username='otro', password='Clave12345')
        respuesta = self.client.get(reverse('descargar_cancion', args=[self.cancion.id]))
        self.assertEqual(respuesta.status_code, 404)
        self.client.logout()
        respuesta = self.client.get(reverse('descargar_cancion', args=[self.cancion.id]))
        self.assertEqual(respuesta.status_code, 302)    # Sin sesión -> al login
        print('\n  [Streaming] usuario sin compra -> 404 | sin sesión -> login')


class DetalleCancionTest(TestCase):
    """CP-021 | RF-10 Ficha de canción: datos y canciones relacionadas; las retiradas no se muestran."""

    def test_ficha_y_relacionadas(self):
        """CP-021 b: ficha de canción con canciones relacionadas"""
        levels = crear_cancion_prueba('Levels', 'Avicii', genero='Progressive House')
        crear_cancion_prueba('Wake Me Up', 'Avicii', genero='Pop')
        crear_cancion_prueba('Clarity', 'Zedd', genero='Electro House')
        respuesta = self.client.get(reverse('detalle_cancion', args=[levels.id]))
        relacionadas = [c.titulo for c in respuesta.context['relacionadas']]
        self.assertEqual(relacionadas, ['Wake Me Up'])
        print(f'\n  [Ficha] Levels -> relacionadas={relacionadas}')

    def test_cancion_retirada_da_404(self):
        """CP-021 d: una canción retirada no se muestra al público"""
        retirada = crear_cancion_prueba('Retirada', 'X', disponible=False)
        respuesta = self.client.get(reverse('detalle_cancion', args=[retirada.id]))
        self.assertEqual(respuesta.status_code, 404)
        print('\n  [Ficha] canción retirada -> 404')


class PlaylistTest(TestCase):
    """CP-017 | RF-12 Playlists: crear, agregar solo canciones compradas, quitar y eliminar."""

    def setUp(self):
        self.usuario = User.objects.create_user('cliente', password='Cliente12345')
        self.comprada = crear_cancion_prueba('Levels', 'Avicii')
        self.no_comprada = crear_cancion_prueba('Clarity', 'Zedd')
        pedido = Pedido.objects.create(usuario=self.usuario)
        DetallePedido.objects.create(pedido=pedido, cancion=self.comprada)
        pedido.pagar()
        self.client.login(username='cliente', password='Cliente12345')

    def crear_playlist(self, nombre='Para entrenar'):
        return self.client.post(reverse('mis_playlists'), {'nombre': nombre, 'descripcion': ''})

    def test_crear_agregar_quitar_eliminar(self):
        """CP-017 a: crear playlist, agregar, quitar y eliminar"""
        self.crear_playlist()
        playlist = Playlist.objects.get(usuario=self.usuario)

        self.client.post(reverse('agregar_a_playlist'), {'playlist_id': playlist.id, 'cancion_id': self.comprada.id})
        self.assertEqual(list(playlist.canciones.all()), [self.comprada])

        self.client.post(reverse('quitar_de_playlist', args=[playlist.id, self.comprada.id]))
        self.assertEqual(playlist.canciones.count(), 0)

        self.client.post(reverse('eliminar_playlist', args=[playlist.id]))
        self.assertFalse(Playlist.objects.filter(id=playlist.id).exists())
        print('\n  [Playlist] crear -> agregar -> quitar -> eliminar OK')

    def test_no_agregar_cancion_no_comprada(self):
        """CP-017 b: no se agrega a una playlist una canción no comprada"""
        self.crear_playlist()
        playlist = Playlist.objects.get(usuario=self.usuario)
        respuesta = self.client.post(
            reverse('agregar_a_playlist'),
            {'playlist_id': playlist.id, 'cancion_id': self.no_comprada.id}, follow=True,
        )
        self.assertEqual(playlist.canciones.count(), 0)
        self.assertContains(respuesta, 'Solo puedes agregar canciones que ya compraste.')
        print('\n  [Playlist] canción no comprada -> rechazada')

    def test_nombre_repetido_y_playlist_ajena(self):
        """CP-017 c: nombre repetido rechazado y playlist ajena protegida"""
        self.crear_playlist()
        respuesta = self.crear_playlist('para ENTRENAR')
        self.assertContains(respuesta, 'Ya tienes una playlist con ese nombre.')

        ajena = Playlist.objects.create(usuario=User.objects.create_user('otro'), nombre='Privada')
        self.assertEqual(self.client.get(reverse('ver_playlist', args=[ajena.id])).status_code, 404)
        print('\n  [Playlist] nombre repetido rechazado | playlist ajena -> 404')


class PerfilYContrasenaTest(TestCase):
    """CP-003/CP-006 | RF-17 Perfil: editar datos, cambiar contraseña y recuperar contraseña por correo."""

    def setUp(self):
        self.usuario = User.objects.create_user(
            'cliente', 'cliente@correo.com', 'Cliente12345', first_name='Cliente'
        )

    def test_editar_perfil(self):
        """CP-003 a: el cliente edita su nombre y correo"""
        self.client.login(username='cliente', password='Cliente12345')
        self.client.post(reverse('perfil'), {'first_name': 'Camila', 'last_name': 'Rojas', 'email': 'camila@correo.com'})
        self.usuario.refresh_from_db()
        self.assertEqual((self.usuario.first_name, self.usuario.email), ('Camila', 'camila@correo.com'))
        print(f'\n  [Perfil] datos actualizados -> {self.usuario.first_name} {self.usuario.last_name}')

    def test_cambiar_contrasena(self):
        """CP-003 b: el cliente cambia su contraseña"""
        self.client.login(username='cliente', password='Cliente12345')
        respuesta = self.client.post(reverse('cambiar_clave'), {
            'old_password': 'Cliente12345', 'new_password1': 'NuevaClave2026', 'new_password2': 'NuevaClave2026',
        })
        self.assertRedirects(respuesta, reverse('perfil'))
        self.usuario.refresh_from_db()
        self.assertTrue(self.usuario.check_password('NuevaClave2026'))
        print('\n  [Contraseña] cambio con la clave actual correcta -> OK')

    def test_recuperar_contrasena_por_correo(self):
        """CP-006: recuperar la contraseña con el enlace enviado al correo"""
        respuesta = self.client.post(reverse('password_reset'), {'email': 'cliente@correo.com'})
        self.assertRedirects(respuesta, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/accounts/recuperar/', mail.outbox[0].body)

        # Abrir el enlace del correo y poner una contraseña nueva
        enlace = re.search(r'https?://[^/]+(/accounts/recuperar/\S+)', mail.outbox[0].body).group(1)
        formulario = self.client.get(enlace, follow=True)
        self.client.post(formulario.redirect_chain[-1][0], {
            'new_password1': 'Recuperada2026', 'new_password2': 'Recuperada2026',
        })
        self.usuario.refresh_from_db()
        self.assertTrue(self.usuario.check_password('Recuperada2026'))
        print(f'\n  [Recuperar] correo enviado a {mail.outbox[0].to[0]} -> contraseña restablecida')


class PanelVentasTest(TestCase):
    """CP-019 | RF-18 Panel de ventas: solo administradores; indicadores correctos."""

    def test_panel(self):
        """CP-019 b: panel de ventas solo para el administrador, con indicadores correctos"""
        cliente = User.objects.create_user('cliente', password='Cliente12345')
        User.objects.create_superuser('admin', 'admin@electrox.com', 'Admin12345')
        pedido = Pedido.objects.create(usuario=cliente)
        DetallePedido.objects.create(pedido=pedido, cancion=crear_cancion_prueba('Levels', 'Avicii', precio='3500.00'))
        pedido.pagar()

        self.client.login(username='cliente', password='Cliente12345')
        self.assertEqual(self.client.get(reverse('panel_ventas')).status_code, 302)   # Cliente rechazado

        self.client.login(username='admin', password='Admin12345')
        respuesta = self.client.get(reverse('panel_ventas'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context['indicadores']['ingresos'], Decimal('3500.00'))
        self.assertEqual(respuesta.context['indicadores']['pedidos'], 1)
        self.assertEqual(respuesta.context['ventas_por_mes'][-1]['total'], Decimal('3500.00'))
        print(f'\n  [Panel] cliente -> rechazado | admin -> ingresos={respuesta.context["indicadores"]["ingresos"]}')

        # Regresión: la lista y el formulario de pedidos del admin deben abrir con
        # pedidos guardados (antes date_hierarchy fallaba con el MySQL de Laragon).
        self.assertEqual(self.client.get(reverse('admin:tienda_pedido_changelist')).status_code, 200)
        self.assertEqual(self.client.get(reverse('admin:tienda_pedido_change', args=[pedido.id])).status_code, 200)


class AdminCompletoTest(TestCase):
    """CP-015 | RF-09/RF-18 Panel de administración: todas las pantallas abren y las reglas se cumplen."""

    def setUp(self):
        self.admin = User.objects.create_superuser('admin', 'admin@electrox.com', 'Admin12345')
        self.cliente = User.objects.create_user('cliente', password='Cliente12345')
        self.levels = crear_cancion_prueba('Levels', 'Avicii', precio='3500.00')
        self.clarity = crear_cancion_prueba('Clarity', 'Zedd', precio='4000.00')
        self.pedido = Pedido.objects.create(usuario=self.cliente)
        self.detalle = DetallePedido.objects.create(pedido=self.pedido, cancion=self.levels)
        self.pedido.recalcular_total()
        self.playlist = Playlist.objects.create(usuario=self.cliente, nombre='Mix')
        self.client.login(username='admin', password='Admin12345')

    def test_todas_las_pantallas_abren(self):
        """CP-015 e: todas las pantallas del administrador abren"""
        objetos = {
            'tienda_cancion': self.levels, 'tienda_pedido': self.pedido,
            'tienda_detallepedido': self.detalle, 'tienda_playlist': self.playlist,
            'auth_user': self.cliente,
        }
        for nombre, objeto in objetos.items():
            for url in (reverse(f'admin:{nombre}_changelist'), reverse(f'admin:{nombre}_add'),
                        reverse(f'admin:{nombre}_change', args=[objeto.pk])):
                self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(self.client.get(reverse('admin:index')).status_code, 200)
        self.assertContains(self.client.get(reverse('admin:index')), 'Carritos abiertos')
        # Buscador de canciones del formulario del pedido (autocompletar)
        respuesta = self.client.get('/admin/autocomplete/', {
            'term': 'lev', 'app_label': 'tienda', 'model_name': 'detallepedido', 'field_name': 'cancion',
        })
        self.assertContains(respuesta, 'Levels')
        print('\n  [Admin] 15 pantallas + portada + autocompletar -> 200')

    def test_agregar_cancion_al_pedido_recalcula_total(self):
        """CP-015 f: agregar una canción a un pedido desde el admin recalcula el total"""
        respuesta = self.client.post(reverse('admin:tienda_pedido_change', args=[self.pedido.id]), {
            'estado': 'PENDIENTE',
            'detalles-TOTAL_FORMS': '2', 'detalles-INITIAL_FORMS': '1',
            'detalles-MIN_NUM_FORMS': '0', 'detalles-MAX_NUM_FORMS': '1000',
            'detalles-0-id': self.detalle.id, 'detalles-0-pedido': self.pedido.id,
            'detalles-0-cancion': self.levels.id, 'detalles-0-precio_unitario': '3500.00',
            'detalles-1-pedido': self.pedido.id, 'detalles-1-cancion': self.clarity.id,
            'detalles-1-precio_unitario': '',
        })
        self.assertEqual(respuesta.status_code, 302)
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.total, Decimal('7500.00'))
        print(f'\n  [Admin] canción agregada desde el pedido -> total={self.pedido.total}')

    def test_detalle_sin_cancion_muestra_error_y_no_falla(self):
        """CP-015 g: guardar un detalle sin canción muestra el error sin fallar"""
        respuesta = self.client.post(reverse('admin:tienda_detallepedido_add'), {'pedido': self.pedido.id})
        self.assertEqual(respuesta.status_code, 200)        # Antes: error 500
        self.assertContains(respuesta, 'Este campo es obligatorio')
        print('\n  [Admin] detalle sin canción -> mensaje de campo obligatorio (sin error 500)')

    def test_borrar_detalle_recalcula_total(self):
        """CP-015 h: borrar un detalle recalcula el total del pedido"""
        self.client.post(reverse('admin:tienda_detallepedido_delete', args=[self.detalle.id]), {'post': 'yes'})
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.total, Decimal('0'))
        print('\n  [Admin] borrar el detalle -> total del pedido $0')

    def test_acciones_marcar_pagado_y_cancelado(self):
        """CP-015 i: acciones masivas de pagar y cancelar pedidos"""
        vacio = Pedido.objects.create(usuario=self.admin)
        url = reverse('admin:tienda_pedido_changelist')
        respuesta = self.client.post(url, {
            'action': 'marcar_pagados', '_selected_action': [self.pedido.id, vacio.id],
        }, follow=True)
        self.pedido.refresh_from_db()
        vacio.refresh_from_db()
        self.assertEqual(self.pedido.estado, Pedido.Estado.PAGADO)
        self.assertEqual(vacio.estado, Pedido.Estado.PENDIENTE)     # Vacío: no se puede pagar
        self.assertContains(respuesta, 'Tu carrito está vacío.')

        self.client.post(url, {'action': 'marcar_cancelados', '_selected_action': [vacio.id]})
        vacio.refresh_from_db()
        self.assertEqual(vacio.estado, Pedido.Estado.CANCELADO)
        print('\n  [Admin] acción pagar (vacío rechazado) y acción cancelar -> OK')

    def test_total_no_se_edita_a_mano(self):
        """CP-015 j: el total del pedido no se puede editar a mano"""
        self.client.post(reverse('admin:tienda_pedido_change', args=[self.pedido.id]), {
            'estado': 'PENDIENTE', 'total': '1.00',
            'detalles-TOTAL_FORMS': '1', 'detalles-INITIAL_FORMS': '1',
            'detalles-MIN_NUM_FORMS': '0', 'detalles-MAX_NUM_FORMS': '1000',
            'detalles-0-id': self.detalle.id, 'detalles-0-pedido': self.pedido.id,
            'detalles-0-cancion': self.levels.id, 'detalles-0-precio_unitario': '3500.00',
        })
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.total, Decimal('3500.00'))
        print('\n  [Admin] intento de poner total=$1 a mano -> ignorado, sigue $3.500')


# =====================================================================
# TERCERA ETAPA: cupones, factura, favoritos, reseñas, catálogo avanzado
# y canciones con portada/muestra externa (techno real de iTunes).
# =====================================================================
class CuponesTest(TestCase):
    """CP-016 | RF-15 Cupones: aplicar, rechazar inválidos y volver a validar al pagar."""

    def setUp(self):
        self.usuario = User.objects.create_user('cliente', password='Cliente12345')
        self.client.login(username='cliente', password='Cliente12345')
        self.cancion = crear_cancion_prueba('Selected', 'Charlotte de Witte', genero='Techno', precio='4800.00')
        self.client.post(reverse('crear_pedido', args=[self.cancion.id]))
        self.carrito = Pedido.objects.get(usuario=self.usuario, estado=Pedido.Estado.PENDIENTE)
        Cupon.objects.create(codigo='TECHNO20', porcentaje=20)
        Cupon.objects.create(codigo='VENCIDO5', porcentaje=5, fecha_fin=date(2020, 1, 1))
        Cupon.objects.create(codigo='APAGADO', porcentaje=50, activo=False)

    def test_aplicar_cupon_y_pagar(self):
        """CP-016 a: aplicar un cupón válido y pagar con descuento"""
        respuesta = self.client.post(reverse('aplicar_cupon'), {'codigo': 'techno20'}, follow=True)
        self.carrito.refresh_from_db()
        self.assertEqual((self.carrito.subtotal, self.carrito.descuento, self.carrito.total),
                         (Decimal('4800.00'), Decimal('960'), Decimal('3840.00')))
        self.assertContains(respuesta, 'Cupón TECHNO20 aplicado')
        self.assertContains(respuesta, '-$960')

        self.client.post(reverse('pagar_carrito'))
        self.carrito.refresh_from_db()
        self.assertEqual(self.carrito.estado, Pedido.Estado.PAGADO)
        self.assertEqual(self.carrito.cupon.usos, 1)
        print(f'\n  [Cupón] TECHNO20 -> subtotal $4.800 - descuento $960 = total ${self.carrito.total:.0f} | pagado')

    def test_cupones_invalidos(self):
        """CP-016 b: cupones inexistente, vencido e inactivo son rechazados"""
        for codigo, mensaje in [('NOEXISTE', 'no existe'), ('VENCIDO5', 'ya venció'), ('APAGADO', 'no está activo')]:
            respuesta = self.client.post(reverse('aplicar_cupon'), {'codigo': codigo}, follow=True)
            self.assertContains(respuesta, mensaje)
        self.carrito.refresh_from_db()
        self.assertIsNone(self.carrito.cupon)
        print('\n  [Cupón] inexistente / vencido / inactivo -> rechazados')

    def test_limite_de_usos_y_revalidacion_al_pagar(self):
        """CP-016 c: el cupón se revalida al pagar (límite de usos)"""
        cupon = Cupon.objects.create(codigo='UNICO', porcentaje=10, usos_maximos=1)
        self.client.post(reverse('aplicar_cupon'), {'codigo': 'UNICO'})
        # Mientras tanto otro cliente gasta el único uso
        otro = User.objects.create_user('otro')
        pedido_otro = Pedido.objects.create(usuario=otro, cupon=cupon)
        DetallePedido.objects.create(pedido=pedido_otro, cancion=crear_cancion_prueba('Otra', 'X'))
        pedido_otro.pagar()

        respuesta = self.client.post(reverse('pagar_carrito'), follow=True)
        self.carrito.refresh_from_db()
        self.assertEqual(self.carrito.estado, Pedido.Estado.PENDIENTE)   # No se cobra
        self.assertIsNone(self.carrito.cupon)                             # Se quitó el cupón
        self.assertEqual(self.carrito.total, Decimal('4800.00'))
        self.assertContains(respuesta, 'límite de usos')
        print('\n  [Cupón] agotado entre aplicar y pagar -> pago detenido y cupón quitado')


class FacturaTest(TestCase):
    """CP-019 | RF-16 Factura: solo pedidos pagados y solo su dueño (o el administrador)."""

    def setUp(self):
        self.ana = User.objects.create_user('ana', password='Clave12345', first_name='Ana')
        self.luis = User.objects.create_user('luis', password='Clave12345')
        self.pedido = Pedido.objects.create(usuario=self.ana)
        DetallePedido.objects.create(pedido=self.pedido, cancion=crear_cancion_prueba('Levels', 'Avicii', precio='3500.00'))
        self.pedido.pagar()

    def test_factura(self):
        """CP-019 a: factura solo para pedidos pagados de su dueño o del administrador"""
        self.client.login(username='ana', password='Clave12345')
        respuesta = self.client.get(reverse('factura', args=[self.pedido.id]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, f'FAC-{self.pedido.id:06d}')
        self.assertContains(respuesta, 'Levels')
        self.assertContains(respuesta, '$3.500')
        self.assertContains(respuesta, 'window.print()')

        self.client.login(username='luis', password='Clave12345')
        self.assertEqual(self.client.get(reverse('factura', args=[self.pedido.id])).status_code, 404)

        carrito = Pedido.objects.create(usuario=self.ana)
        self.client.login(username='ana', password='Clave12345')
        self.assertEqual(self.client.get(reverse('factura', args=[carrito.id])).status_code, 404)

        User.objects.create_superuser('admin', 'a@a.com', 'Admin12345')
        self.client.login(username='admin', password='Admin12345')
        self.assertEqual(self.client.get(reverse('factura', args=[self.pedido.id])).status_code, 200)
        print(f'\n  [Factura] FAC-{self.pedido.id:06d}: dueña 200 | otro 404 | sin pagar 404 | admin 200')


class FavoritosTest(TestCase):
    """CP-018 | RF-13 Favoritos: el botón ♥ agrega y quita; la lista es personal."""

    def test_alternar_favorito(self):
        """CP-018 a: marcar y desmarcar favoritos"""
        usuario = User.objects.create_user('cliente', password='Cliente12345')
        cancion = crear_cancion_prueba('Grey', 'Kölsch')
        self.client.login(username='cliente', password='Cliente12345')

        self.client.post(reverse('alternar_favorito', args=[cancion.id]))
        self.assertTrue(Favorito.objects.filter(usuario=usuario, cancion=cancion).exists())
        respuesta = self.client.get(reverse('mis_favoritos'))
        self.assertContains(respuesta, 'Grey')
        self.assertContains(respuesta, 'boton-favorito activo')

        self.client.post(reverse('alternar_favorito', args=[cancion.id]))
        self.assertFalse(Favorito.objects.exists())

        self.client.logout()
        self.assertEqual(self.client.post(reverse('alternar_favorito', args=[cancion.id])).status_code, 302)
        self.assertFalse(Favorito.objects.exists())
        print('\n  [Favoritos] ♥ agrega -> ♥ quita | sin sesión -> login')


class ResenasTest(TestCase):
    """CP-018 | RF-14 Reseñas: solo quien compró califica; una por usuario (se edita); promedio en el catálogo."""

    def setUp(self):
        self.cancion = crear_cancion_prueba('The Bells', 'Jeff Mills', genero='Techno')
        self.comprador = User.objects.create_user('ana', password='Clave12345')
        self.curioso = User.objects.create_user('luis', password='Clave12345')
        pedido = Pedido.objects.create(usuario=self.comprador)
        DetallePedido.objects.create(pedido=pedido, cancion=self.cancion)
        pedido.pagar()

    def test_comprador_resena_y_edita(self):
        """CP-018 b: el comprador califica y edita su reseña"""
        self.client.login(username='ana', password='Clave12345')
        url = reverse('guardar_resena', args=[self.cancion.id])
        self.client.post(url, {'calificacion': '4', 'comentario': 'Un clásico'})
        self.client.post(url, {'calificacion': '5', 'comentario': 'Obra maestra'})
        resena = Resena.objects.get()
        self.assertEqual((resena.calificacion, resena.comentario), (5, 'Obra maestra'))

        respuesta = self.client.get(reverse('lista_canciones'))
        self.assertContains(respuesta, '★★★★★')
        self.assertEqual(respuesta.context['canciones'][0].promedio, 5)
        print('\n  [Reseñas] comprador califica 4★ y la edita a 5★ -> una sola reseña, promedio 5')

    def test_no_comprador_no_puede_resenar(self):
        """CP-018 c: quien no compró no puede calificar"""
        self.client.login(username='luis', password='Clave12345')
        respuesta = self.client.post(reverse('guardar_resena', args=[self.cancion.id]),
                                     {'calificacion': '1', 'comentario': 'Spam'}, follow=True)
        self.assertFalse(Resena.objects.exists())
        self.assertContains(respuesta, 'Solo puedes reseñar canciones que compraste.')
        print('\n  [Reseñas] usuario que no compró -> rechazado')

    def test_calificacion_fuera_de_rango(self):
        """CP-018 d: calificación fuera del rango 1 a 5 es rechazada"""
        self.client.login(username='ana', password='Clave12345')
        self.client.post(reverse('guardar_resena', args=[self.cancion.id]), {'calificacion': '9'})
        self.assertFalse(Resena.objects.exists())
        print('\n  [Reseñas] calificación 9 -> rechazada (solo 1 a 5)')


class CatalogoAvanzadoTest(TestCase):
    """CP-008/CP-021 | RF-03/RF-10 Catálogo: ordenar, filtrar por precio y página de artista."""

    def setUp(self):
        self.barata = crear_cancion_prueba('Barata', 'Amelie Lens', genero='Techno', precio='3000.00')
        self.media = crear_cancion_prueba('Media', 'Amelie Lens', genero='Techno', precio='4000.00')
        self.cara = crear_cancion_prueba('Cara', 'Jeff Mills', genero='Techno', precio='5000.00')

    def titulos(self, **parametros):
        respuesta = self.client.get(reverse('lista_canciones'), parametros)
        return [c.titulo for c in respuesta.context['canciones']]

    def test_orden_y_precio(self):
        """CP-008 d: ordenar por precio y filtrar por rango de precio"""
        self.assertEqual(self.titulos(orden='precio_asc'), ['Barata', 'Media', 'Cara'])
        self.assertEqual(self.titulos(orden='precio_desc'), ['Cara', 'Media', 'Barata'])
        self.assertEqual(self.titulos(precio_min='3500', precio_max='4500'), ['Media'])
        self.assertEqual(self.titulos(orden='inventado'), ['Barata', 'Media', 'Cara'])   # orden inválido -> por artista
        self.assertEqual(len(self.titulos(precio_min='abc')), 3)                          # precio inválido -> se ignora
        print('\n  [Catálogo] precio ↑ / precio ↓ / rango $3.500-$4.500 / valores inválidos ignorados')

    def test_orden_mas_vendidas(self):
        """CP-008 e: ordenar por más vendidas"""
        pedido = Pedido.objects.create(usuario=User.objects.create_user('ana'))
        DetallePedido.objects.create(pedido=pedido, cancion=self.cara)
        pedido.pagar()
        self.assertEqual(self.titulos(orden='vendidas')[0], 'Cara')
        print('\n  [Catálogo] orden "más vendidas" -> Cara primero')

    def test_pagina_de_artista(self):
        """CP-021 c: página de artista"""
        respuesta = self.client.get(reverse('artista', args=['amelie lens']))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context['nombre'], 'Amelie Lens')
        self.assertEqual(len(respuesta.context['canciones']), 2)
        self.assertEqual(self.client.get(reverse('artista', args=['Nadie'])).status_code, 404)
        print('\n  [Artista] Amelie Lens -> 2 canciones | artista inexistente -> 404')


class PortadaYMuestraExternaTest(TestCase):
    """CP-021 | RF-04 Canciones reales: portada y muestra oficial por URL (iTunes); botón ▶ en las tarjetas."""

    def test_urls_externas(self):
        """CP-021 e: portada y muestra oficial externa (iTunes) en el catálogo"""
        cancion = crear_cancion_prueba('Selected', 'Charlotte de Witte', genero='Techno')
        cancion.portada_url = 'https://is1-ssl.mzstatic.com/image/thumb/portada/600x600bb.jpg'
        cancion.muestra_url = 'https://audio-ssl.itunes.apple.com/itunes-assets/muestra.m4a'
        cancion.save()
        self.assertEqual(cancion.url_portada, cancion.portada_url)
        self.assertEqual(cancion.url_muestra, cancion.muestra_url)

        respuesta = self.client.get(reverse('lista_canciones'))
        self.assertContains(respuesta, f'data-audio="{cancion.muestra_url}"')
        self.assertContains(respuesta, f'src="{cancion.portada_url}"')

        sin_audio = crear_cancion_prueba('Sin audio', 'X')
        self.assertEqual(sin_audio.url_muestra, '')
        print('\n  [Techno real] portada y muestra externas en la tarjeta (botón ▶ con data-audio)')

    def test_paginas_nuevas_abren(self):
        """CP-021 f: inicio con canción destacada, explorar y ayuda abren"""
        crear_cancion_prueba('Selected', 'Charlotte de Witte', genero='Techno').__class__.objects.update(destacada=True)
        for url in (reverse('inicio'), reverse('explorar'), reverse('ayuda')):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertContains(self.client.get(reverse('inicio')), 'Destacada')
        print('\n  [Diseño] inicio (con canción destacada), explorar y ayuda -> 200')


class CP024RecorridoCompletoUsuarioNuevoTest(TestCase):
    """CP-024 | RF-01, RF-03, RF-05, RF-06, RF-15, RF-16 Recorrido completo de un usuario nuevo.

    Reemplaza en lo funcional a CP-023 (cinco usuarios compran sin ayuda), que no se
    pudo ejecutar por no contar con usuarios externos. Esta prueba NO mide usabilidad:
    comprueba que todo el camino que haría una persona nueva funciona de principio a fin,
    en orden y con la misma sesión, como lo haría desde el navegador.
    """

    def setUp(self):
        crear_cancion_prueba('Levels', 'Avicii', genero='Progressive House', precio='3500.00')
        self.cancion = crear_cancion_prueba('Selected', 'Charlotte de Witte', genero='Techno', precio='4800.00')
        Cupon.objects.create(codigo='TECHNO20', porcentaje=20)

    def test_recorrido_completo(self):
        """CP-024: un visitante se registra, busca, compra con cupón y encuentra su canción"""
        # 1. Llega como visitante y ve el inicio
        self.assertEqual(self.client.get(reverse('inicio')).status_code, 200)
        print('\n  [Paso 1] visitante abre el inicio -> 200')

        # 2. Intenta comprar sin cuenta: lo manda a iniciar sesión
        respuesta = self.client.post(reverse('crear_pedido', args=[self.cancion.id]))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn('/accounts/login/', respuesta['Location'])
        print('  [Paso 2] agregar al carrito sin cuenta -> lo envía a /accounts/login/')

        # 3. Se registra y queda con la sesión iniciada
        respuesta = self.client.post(reverse('registro'), {
            'username': 'nuevo', 'first_name': 'Camila', 'email': 'camila@correo.com',
            'password1': 'ClaveSegura2026', 'password2': 'ClaveSegura2026',
        }, follow=True)
        self.assertTrue(respuesta.context['user'].is_authenticated)
        self.assertContains(respuesta, '¡Bienvenido a ElectroX, Camila!')
        print('  [Paso 3] registro de "nuevo" -> sesión iniciada y mensaje de bienvenida')

        # 4. Busca por artista y encuentra la canción
        respuesta = self.client.get(reverse('lista_canciones'), {'q': 'charlotte'})
        self.assertEqual([c.titulo for c in respuesta.context['canciones']], ['Selected'])
        print('  [Paso 4] búsqueda "charlotte" -> encuentra "Selected"')

        # 5. Abre la ficha y la agrega al carrito
        self.assertContains(self.client.get(reverse('detalle_cancion', args=[self.cancion.id])), 'Agregar al carrito')
        respuesta = self.client.post(reverse('crear_pedido', args=[self.cancion.id]), follow=True)
        self.assertContains(respuesta, 'añadida a tu carrito')
        print('  [Paso 5] ficha de la canción -> agregada al carrito')

        # 6. Aplica el cupón TECHNO20 en el carrito
        respuesta = self.client.post(reverse('aplicar_cupon'), {'codigo': 'TECHNO20'}, follow=True)
        self.assertContains(respuesta, 'Cupón TECHNO20 aplicado')
        carrito = Pedido.objects.get(usuario__username='nuevo', estado=Pedido.Estado.PENDIENTE)
        self.assertEqual(carrito.total, Decimal('3840.00'))
        print(f'  [Paso 6] cupón TECHNO20 -> total ${carrito.total:.0f} (antes $4800)')

        # 7. Paga y ve el mensaje de pago exitoso
        respuesta = self.client.post(reverse('pagar_carrito'), follow=True)
        self.assertContains(respuesta, 'Pago exitoso')
        carrito.refresh_from_db()
        self.assertEqual(carrito.estado, Pedido.Estado.PAGADO)
        print(f'  [Paso 7] pagar -> pedido #{carrito.id} en estado PAGADO')

        # 8. La canción está en su biblioteca y tiene su factura
        biblioteca = self.client.get(reverse('biblioteca'))
        self.assertEqual([c.titulo for c in biblioteca.context['canciones']], ['Selected'])
        self.assertContains(self.client.get(reverse('factura', args=[carrito.id])), f'FAC-{carrito.id:06d}')
        print(f'  [Paso 8] biblioteca -> "Selected" | factura FAC-{carrito.id:06d} disponible')
