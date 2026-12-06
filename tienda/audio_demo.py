"""
Genera un audio de prueba para las canciones de demostración, porque no puedo
usar las canciones originales por derechos de autor. Hace una pista sencilla
con bombo, bajo, arpegio y hi-hat, y cada canción cambia el tempo y el tono
según su número (semilla). Se guarda como WAV de 8 bits para que pese poco.
"""
import io
import math
import random
import wave

FRECUENCIA_MUESTREO = 11025          # muestras por segundo
TONALIDADES = [45, 47, 48, 50, 52, 53, 55]   # notas MIDI de las que arranca cada canción
PROGRESION = [0, -4, -2, -5]         # orden de los acordes
ARPEGIO = [0, 3, 7, 12, 7, 3, 10, 7]  # notas del arpegio


def _frecuencia(nota_midi):
    """Nota MIDI a Hz."""
    return 440.0 * 2 ** ((nota_midi - 69) / 12)


def generar_wav(semilla, segundos):
    """Devuelve los bytes del WAV. La semilla cambia el tempo y el tono."""
    azar = random.Random(semilla)              # misma semilla = mismo sonido
    bpm = 118 + (semilla % 5) * 2              # entre 118 y 126 bpm
    tiempo = 60.0 / bpm                        # segundos de cada pulso
    corchea = tiempo / 2
    raiz = TONALIDADES[semilla % len(TONALIDADES)]

    total = int(FRECUENCIA_MUESTREO * segundos)
    muestras = bytearray(total)
    fundido = FRECUENCIA_MUESTREO // 2         # medio segundo para entrar y salir suave

    for n in range(total):
        t = n / FRECUENCIA_MUESTREO

        num_corchea = int(t / corchea)
        t_corchea = t - num_corchea * corchea
        acorde = PROGRESION[(num_corchea // 16) % len(PROGRESION)]   # cambia de acorde cada 2 compases
        t_tiempo = t % tiempo

        # Bombo
        frec_bombo = 50 + 100 * math.exp(-t_tiempo * 25)
        bombo = math.sin(2 * math.pi * frec_bombo * t_tiempo) * math.exp(-t_tiempo * 9)

        # Bajo
        bajo = math.sin(2 * math.pi * _frecuencia(raiz + acorde - 12) * t) * 0.5 * math.exp(-t_tiempo * 3)

        # Arpegio
        nota = raiz + 12 + acorde + ARPEGIO[num_corchea % len(ARPEGIO)]
        fase = (t * _frecuencia(nota)) % 1.0
        arpegio = (2 * fase - 1) * 0.28 * math.exp(-t_corchea * 7)

        # Hi-hat en el contratiempo
        hihat = (azar.random() * 2 - 1) * 0.18 * math.exp(-t_corchea * 70) if num_corchea % 2 else 0.0

        valor = 0.55 * bombo + bajo * 0.6 + arpegio + hihat

        # Fundido al inicio y al final
        if n < fundido:
            valor *= n / fundido
        elif n > total - fundido:
            valor *= (total - n) / fundido

        valor = max(-1.0, min(1.0, valor))             # que no se pase de -1 a 1
        muestras[n] = int((valor + 1) * 127.5)         # a 0..255 (8 bits)

    # Armo el WAV en memoria
    salida = io.BytesIO()
    with wave.open(salida, 'wb') as archivo:
        archivo.setnchannels(1)                        # mono
        archivo.setsampwidth(1)                        # 8 bits
        archivo.setframerate(FRECUENCIA_MUESTREO)
        archivo.writeframes(bytes(muestras))
    return salida.getvalue()
