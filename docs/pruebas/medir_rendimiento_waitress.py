"""
Medición de rendimiento del catálogo con waitress (servidor de producción).

Sirve para verificar la no conformidad NC-002 (caso de prueba CP-020 b):
el catálogo debe responder en menos de 3 segundos con 100 usuarios
simultáneos y 1000 canciones.

La prueba automática CP-020 b usa el servidor de desarrollo de Django
(LiveServerTestCase), que no está hecho para producción. Este script repite
la misma medición, pero sirviendo ElectroX con waitress.

No toca la base de datos real: crea una base temporal de pruebas
(test_ElectroX), le carga 1000 canciones, mide y la borra al terminar.

Uso (desde la carpeta del proyecto, con MySQL encendido en Laragon):
    py -3.15 docs/pruebas/medir_rendimiento_waitress.py
"""
import logging
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.request import urlopen

# Se agrega la carpeta del proyecto para poder importar la configuración de Django
PROYECTO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROYECTO))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ElectroX.settings')

import django  # noqa: E402

django.setup()

from django.core.wsgi import get_wsgi_application  # noqa: E402
from django.db import connection  # noqa: E402
from django.test.utils import setup_test_environment  # noqa: E402
from django.urls import reverse  # noqa: E402
from waitress import create_server  # noqa: E402

TOTAL_CANCIONES = 1000
USUARIOS_SIMULTANEOS = 100
LIMITE_SEGUNDOS = 3
HILOS_WAITRESS = 8
PUERTO = 0          # 0 = el sistema asigna un puerto libre (Windows reserva algunos rangos)


def cargar_canciones():
    """Crea las mismas 1000 canciones que usa la prueba CP-020."""
    from tienda.models import Cancion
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
        for i in range(TOTAL_CANCIONES)
    ])


def medir(url):
    """Hace 100 peticiones al mismo tiempo y devuelve códigos y tiempos."""
    def visitar(_):
        inicio = time.perf_counter()
        with urlopen(url, timeout=30) as respuesta:
            respuesta.read()
            codigo = respuesta.status
        return codigo, time.perf_counter() - inicio

    inicio_total = time.perf_counter()
    with ThreadPoolExecutor(max_workers=USUARIOS_SIMULTANEOS) as ejecutor:
        resultados = list(ejecutor.map(visitar, range(USUARIOS_SIMULTANEOS)))
    return resultados, time.perf_counter() - inicio_total


def main():
    # waitress avisa cada vez que una petición queda en cola esperando un hilo
    # libre ("Task queue depth is N"). Es normal con 100 usuarios y 8 hilos,
    # así que se ocultan esos avisos para que solo se vea el resultado.
    logging.getLogger('waitress.queue').setLevel(logging.ERROR)
    setup_test_environment()
    nombre_original = connection.settings_dict['NAME']
    # Crea test_ElectroX con todas las migraciones (la base real no se toca)
    connection.creation.create_test_db(verbosity=0, autoclobber=True)
    servidor = None
    try:
        cargar_canciones()
        servidor = create_server(get_wsgi_application(), host='127.0.0.1', port=PUERTO,
                                 threads=HILOS_WAITRESS, backlog=1024)
        threading.Thread(target=servidor.run, daemon=True).start()
        url = f'http://127.0.0.1:{servidor.effective_port}{reverse("lista_canciones")}'
        urlopen(url, timeout=30).read()          # Primera visita para "calentar" el servidor

        resultados, total = medir(url)
        codigos = [c for c, _ in resultados]
        tiempos = sorted(s for _, s in resultados)
        promedio = sum(tiempos) / len(tiempos)
        p95 = tiempos[int(len(tiempos) * 0.95) - 1]
        cumple = codigos.count(200) == USUARIOS_SIMULTANEOS and tiempos[-1] < LIMITE_SEGUNDOS

        print(f'CP-020 b con waitress ({HILOS_WAITRESS} hilos) | {TOTAL_CANCIONES} canciones | '
              f'{USUARIOS_SIMULTANEOS} usuarios simultáneos')
        print(f'  respuestas 200 = {codigos.count(200)}/{len(codigos)}')
        print(f'  tiempo mínimo = {tiempos[0]:.3f} s | promedio = {promedio:.3f} s | '
              f'p95 = {p95:.3f} s | máximo = {tiempos[-1]:.3f} s | duración total = {total:.2f} s')
        print(f'  límite = {LIMITE_SEGUNDOS} s -> {"CUMPLE" if cumple else "NO CUMPLE"}')
        return 0 if cumple else 1
    finally:
        if servidor is not None:
            servidor.close()
        connection.creation.destroy_test_db(nombre_original, verbosity=0)


if __name__ == '__main__':
    sys.exit(main())
