"""
Carga canciones reales de techno desde la API de iTunes (necesita internet):
    py manage.py cargar_techno

Guarda los datos de la canción y los links de la portada y de la muestra
de 30 segundos. No descargo ninguna canción, el navegador las carga desde
Apple. Si la canción ya existe la actualiza en vez de repetirla.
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

# (artista, título, precio)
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
    # Clásicos que ya estaban en la BD
    ('Derrick May', 'Strings of Life', 4500),
    ('Plastikman', 'Spastik', 4300),
    ('Aphex Twin', 'Windowlicker', 4500),
]

# Cuántas quedan como destacadas en el inicio
DESTACADAS = 7


def _normalizar(texto):
    """Para comparar textos sin importar mayúsculas."""
    return ' '.join(texto.casefold().split())


class Command(BaseCommand):
    help = 'Carga canciones reales de techno con portada y muestra oficial (iTunes Search API).'

    def buscar(self, artista, titulo):
        """Busca en iTunes y devuelve el resultado que coincida, o None."""
        parametros = urlencode({'term': f'{artista} {titulo}', 'entity': 'song', 'limit': 15, 'country': 'us'})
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

            # Cambio el tamaño en la URL para tener la portada en 600x600
            portada = datos['artworkUrl100'].replace('100x100bb', '600x600bb')
            lanzamiento = date.fromisoformat(datos['releaseDate'][:10]) if datos.get('releaseDate') else date(2020, 1, 1)
            duracion = timedelta(milliseconds=datos.get('trackTimeMillis') or 300000)

            # Si ya existe con el nombre de mi lista actualizo esa para no repetirla
            existente = Cancion.objects.filter(titulo__iexact=titulo, artista__iexact=artista).first()
            filtro = {'pk': existente.pk} if existente else {
                'titulo': datos['trackName'], 'artista': datos['artistName'],
            }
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

        # Las primeras quedan destacadas (las del final son clásicos)
        for posicion, cancion in enumerate(encontradas):
            Cancion.objects.filter(pk=cancion.pk).update(destacada=posicion < DESTACADAS)

        self.stdout.write(self.style.SUCCESS(f'Canciones de techno cargadas: {len(encontradas)} de {len(CANCIONES_TECHNO)}'))
