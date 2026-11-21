"""
=====================================================================
 ElectroX - Comando para cargar canciones REALES de techno
=====================================================================

Uso (necesita internet):

    py manage.py cargar_techno

Para cada canción de la lista CANCIONES_TECHNO consulta la API pública de
búsqueda de Apple (iTunes Search API) y guarda:
    - título, artista, álbum, duración y fecha de lanzamiento reales,
    - la URL de la portada oficial del álbum (600x600),
    - la URL de la MUESTRA OFICIAL de 30 segundos.

Importante sobre derechos de autor:
    No se descarga ni se guarda ninguna canción. Solo se guardan las
    DIRECCIONES de la portada y de la muestra; el navegador del cliente las
    reproduce directamente desde los servidores de Apple, que es el uso
    previsto de estas muestras (así lo hacen las tiendas de música reales).

Cómo funciona la API:
    https://itunes.apple.com/search?term=<texto>&entity=song&limit=10
    devuelve un JSON con una lista "results"; cada resultado trae, entre
    otros: trackName, artistName, collectionName, previewUrl,
    artworkUrl100, trackTimeMillis y releaseDate.

Se puede ejecutar varias veces: si la canción ya existe, se actualizan sus
datos en lugar de duplicarla.
"""
import json
from datetime import date, timedelta
from decimal import Decimal
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.core.management.base import BaseCommand

from tienda.models import Cancion

API_ITUNES = 'https://itunes.apple.com/search'

# (artista, título, precio). Clásicos y éxitos actuales del techno.
CANCIONES_TECHNO = [
    ('Charlotte de Witte', 'Selected', 4800),
    ('Amelie Lens', 'In My Mind', 4500),
    ('Adam Beyer', 'Your Mind', 4500),
    ('Enrico Sangiuliano', 'Symbiosis', 4600),
    ('Boris Brejcha', 'Gravity', 4200),
    ('Carl Cox', 'I Want You (Forever)', 4000),
    ('Jeff Mills', 'The Bells', 5000),
    ('Laurent Garnier', 'The Man With the Red Face', 5200),
    ('Joris Voorn', 'Ringo', 3900),
    ('Stephan Bodzin', 'Singularity', 4700),
    ('Paul Kalkbrenner', 'Sky and Sand', 4400),
    ('Maceo Plex', 'Conjure Superstar', 4300),
    ('Kölsch', 'Grey', 4100),
    ('ANNA', 'Hidden Beauties', 4600),
    ('Nina Kraviz', 'Ghetto Kraviz', 4200),
    # Clásicos que ya estaban en la base de datos original del proyecto
    ('Derrick May', 'Strings of Life', 4500),
    ('Plastikman', 'Spastik', 4300),
    ('Aphex Twin', 'Windowlicker', 4500),
]

# Cuántas de las canciones encontradas se marcan como destacadas (banner de inicio).
DESTACADAS = 7


def _normalizar(texto):
    """Minúsculas y sin espacios extra, para comparar textos sin importar mayúsculas."""
    return ' '.join(texto.casefold().split())


class Command(BaseCommand):
    help = 'Carga canciones reales de techno con portada y muestra oficial (iTunes Search API).'

    def buscar(self, artista, titulo):
        """
        Consulta la API y devuelve el primer resultado cuyo artista y título
        coincidan con los buscados (o None si no hay coincidencia).
        """
        parametros = urlencode({'term': f'{artista} {titulo}', 'entity': 'song', 'limit': 15, 'country': 'us'})
        # Se envía un User-Agent genérico (sin datos personales).
        peticion = Request(f'{API_ITUNES}?{parametros}', headers={'User-Agent': 'ElectroX-demo/1.0'})
        with urlopen(peticion, timeout=20) as respuesta:
            resultados = json.load(respuesta).get('results', [])

        for resultado in resultados:
            if (_normalizar(artista) in _normalizar(resultado.get('artistName', ''))
                    and _normalizar(titulo).split(' (')[0] in _normalizar(resultado.get('trackName', ''))
                    and resultado.get('previewUrl')):
                return resultado
        return None

    def handle(self, *args, **opciones):
        encontradas = []
        for artista, titulo, precio in CANCIONES_TECHNO:
            try:
                datos = self.buscar(artista, titulo)
            except (URLError, TimeoutError, json.JSONDecodeError) as error:
                self.stderr.write(self.style.ERROR(f'Sin conexión con iTunes ({error}). ¿Hay internet?'))
                return

            if datos is None:
                self.stdout.write(self.style.WARNING(f'  No encontrada en iTunes: {artista} - {titulo}'))
                continue

            # La portada viene en 100x100; cambiando el tamaño en la URL se obtiene 600x600.
            portada = datos['artworkUrl100'].replace('100x100bb', '600x600bb')
            lanzamiento = date.fromisoformat(datos['releaseDate'][:10]) if datos.get('releaseDate') else date(2020, 1, 1)
            duracion = timedelta(milliseconds=datos.get('trackTimeMillis') or 300000)

            # Si la canción ya existe con el nombre de NUESTRA lista, se actualiza esa
            # (así no se duplican las canciones que ya estaban en la base de datos).
            existente = Cancion.objects.filter(titulo__iexact=titulo, artista__iexact=artista).first()
            filtro = {'pk': existente.pk} if existente else {
                'titulo': datos['trackName'], 'artista': datos['artistName'],
            }
            # update_or_create: si existe la actualiza con 'defaults'; si no, la crea.
            cancion, creada = Cancion.objects.update_or_create(
                **filtro,
                defaults={
                    'album': datos.get('collectionName', datos['trackName'])[:150],
                    'genero': 'Techno',
                    'precio': Decimal(precio),
                    'duracion': duracion,
                    'fecha_lanzamiento': lanzamiento,
                    'portada_url': portada,
                    'muestra_url': datos['previewUrl'],
                    'disponible': True,
                },
            )
            encontradas.append(cancion)
            accion = 'creada' if creada else 'actualizada'
            self.stdout.write(f'  {accion}: {cancion.artista} - {cancion.titulo}')

        # Las primeras canciones encontradas se muestran en el banner de inicio.
        # (Las del final de la lista son clásicos: no se destacan.)
        for posicion, cancion in enumerate(encontradas):
            Cancion.objects.filter(pk=cancion.pk).update(destacada=posicion < DESTACADAS)

        self.stdout.write(self.style.SUCCESS(f'Canciones de techno cargadas: {len(encontradas)} de {len(CANCIONES_TECHNO)}'))
