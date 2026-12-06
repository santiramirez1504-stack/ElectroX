"""
Mide el catálogo con waitress para cerrar la NC-002 (CP-020 b): 100 usuarios
al mismo tiempo con 1000 canciones, cada respuesta en menos de 3 segundos.
La prueba automática usa el servidor de desarrollo, que es más lento.
Usa una base temporal (test_ElectroX), la real no se toca.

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

# Para poder importar la configuración de Django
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
PUERTO = 0          # 0 = cualquier puerto libre


def cargar_canciones():
    """Las mismas 1000 canciones de la prueba CP-020."""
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
    """100 peticiones al mismo tiempo."""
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
    # Oculto los avisos de cola de waitress para que solo se vea el resultado
    logging.getLogger('waitress.queue').setLevel(logging.ERROR)
    setup_test_environment()
    nombre_original = connection.settings_dict['NAME']
    # Crea la base de pruebas
    connection.creation.create_test_db(verbosity=0, autoclobber=True)
    servidor = None
    try:
        cargar_canciones()
        servidor = create_server(get_wsgi_application(), host='127.0.0.1', port=PUERTO,
                                 threads=HILOS_WAITRESS, backlog=1024)
        threading.Thread(target=servidor.run, daemon=True).start()
        url = f'http://127.0.0.1:{servidor.effective_port}{reverse("lista_canciones")}'
        urlopen(url, timeout=30).read()          # primera visita para calentar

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
