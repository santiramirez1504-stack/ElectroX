"""
=====================================================================
 ElectroX - Generador de audio de demostración (tienda/audio_demo.py)
=====================================================================

Las canciones de demostración no tienen audio real (por derechos de
autor no podemos usar las canciones originales). Para que el reproductor
de la tienda funcione en la demostración, este módulo SINTETIZA una
pista electrónica sencilla, muestra por muestra, solo con Python:

    - Bombo (kick) en cada tiempo, como en la música house.
    - Bajo que sigue la nota raíz del acorde.
    - Arpegio (notas del acorde una tras otra) en corcheas.
    - Hi-hat (ruido corto) en los contratiempos.

Conceptos:
    * Un sonido digital es una lista de números (muestras). Se toman
      FRECUENCIA_MUESTREO muestras por segundo.
    * Una nota es una onda que se repite f veces por segundo (Hz).
      La nota MIDI m tiene frecuencia 440 * 2^((m - 69) / 12).
    * La "envolvente" (exp(-t * k)) hace que cada golpe suene fuerte al
      principio y se apague rápido.
    * El archivo WAV guarda esas muestras sin comprimir. Usamos 8 bits
      (valores 0 a 255) y un solo canal para que los archivos sean livianos.

Cada canción usa una "semilla" distinta (su número), que cambia el tempo
y la tonalidad, así todas suenan diferente.
"""
import io
import math
import random
import wave

FRECUENCIA_MUESTREO = 11025          # Muestras por segundo (calidad de radio AM, suficiente para la demo)
TONALIDADES = [45, 47, 48, 50, 52, 53, 55]   # Notas MIDI raíz (La2, Si2, Do3, Re3, Mi3, Fa3, Sol3)
PROGRESION = [0, -4, -2, -5]         # Acordes: i - VI - VII - v (típica de la música electrónica)
ARPEGIO = [0, 3, 7, 12, 7, 3, 10, 7]  # Notas de un acorde menor, en orden


def _frecuencia(nota_midi):
    """Convierte una nota MIDI en su frecuencia en Hz."""
    return 440.0 * 2 ** ((nota_midi - 69) / 12)


def generar_wav(semilla, segundos):
    """
    Devuelve los bytes de un archivo WAV con una pista sintetizada.

    semilla:  número que define tempo y tonalidad.
    segundos: duración de la pista.
    """
    azar = random.Random(semilla)              # Azar repetible: misma semilla = mismo sonido
    bpm = 118 + (semilla % 5) * 2              # Tempo entre 118 y 126 pulsos por minuto
    tiempo = 60.0 / bpm                        # Duración de un pulso (negra) en segundos
    corchea = tiempo / 2
    raiz = TONALIDADES[semilla % len(TONALIDADES)]

    total = int(FRECUENCIA_MUESTREO * segundos)
    muestras = bytearray(total)
    fundido = FRECUENCIA_MUESTREO // 2         # Medio segundo de entrada y salida suaves

    for n in range(total):
        t = n / FRECUENCIA_MUESTREO

        # ¿En qué corchea y en qué compás estamos?
        num_corchea = int(t / corchea)
        t_corchea = t - num_corchea * corchea                 # Tiempo desde que empezó la corchea
        acorde = PROGRESION[(num_corchea // 16) % len(PROGRESION)]   # Cambia de acorde cada 2 compases
        t_tiempo = t % tiempo                                 # Tiempo desde el último pulso

        # Bombo: onda senoidal que baja de tono muy rápido (de ~150 Hz a 50 Hz).
        frec_bombo = 50 + 100 * math.exp(-t_tiempo * 25)
        bombo = math.sin(2 * math.pi * frec_bombo * t_tiempo) * math.exp(-t_tiempo * 9)

        # Bajo: senoidal en la raíz del acorde, una octava abajo.
        bajo = math.sin(2 * math.pi * _frecuencia(raiz + acorde - 12) * t) * 0.5 * math.exp(-t_tiempo * 3)

        # Arpegio: onda "diente de sierra" (sonido brillante de sintetizador).
        nota = raiz + 12 + acorde + ARPEGIO[num_corchea % len(ARPEGIO)]
        fase = (t * _frecuencia(nota)) % 1.0
        arpegio = (2 * fase - 1) * 0.28 * math.exp(-t_corchea * 7)

        # Hi-hat: ruido aleatorio muy corto en las corcheas impares (contratiempo).
        hihat = (azar.random() * 2 - 1) * 0.18 * math.exp(-t_corchea * 70) if num_corchea % 2 else 0.0

        valor = 0.55 * bombo + bajo * 0.6 + arpegio + hihat

        # Entrada y salida suaves para que no "golpee" al empezar y terminar.
        if n < fundido:
            valor *= n / fundido
        elif n > total - fundido:
            valor *= (total - n) / fundido

        valor = max(-1.0, min(1.0, valor))             # Recorta para no saturar
        muestras[n] = int((valor + 1) * 127.5)         # De [-1, 1] a [0, 255] (8 bits)

    # Escribe el encabezado WAV + las muestras en memoria (no en disco).
    salida = io.BytesIO()
    with wave.open(salida, 'wb') as archivo:
        archivo.setnchannels(1)                        # Mono
        archivo.setsampwidth(1)                        # 1 byte por muestra (8 bits)
        archivo.setframerate(FRECUENCIA_MUESTREO)
        archivo.writeframes(bytes(muestras))
    return salida.getvalue()
