"""
=====================================================================
 ElectroX - Comando para probar el envío de correos
=====================================================================

Uso:
    py -3.15 manage.py probar_correo destino@gmail.com

Envía un correo de prueba y explica el resultado:
  - Si no hay credenciales en .env, avisa que está en modo consola.
  - Si Gmail rechaza el usuario o la contraseña, explica cómo corregirlo.
  - Si todo sale bien, el correo debe llegar en menos de un minuto.
"""
import smtplib
import socket

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Envía un correo de prueba para verificar la configuración de Gmail.'

    def add_arguments(self, parser):
        parser.add_argument('destino', help='Correo que recibirá la prueba.')

    def handle(self, *args, **opciones):
        destino = opciones['destino']

        if 'console' in settings.EMAIL_BACKEND:
            self.stdout.write(self.style.WARNING(
                'Modo CONSOLA: no hay EMAIL_HOST_USER / EMAIL_HOST_PASSWORD en el archivo .env.\n'
                'El correo se imprimirá aquí abajo y NO llegará a ninguna bandeja.\n'
                'Para enviar de verdad, copia .env.ejemplo como .env y llena tus datos.\n'
            ))

        self.stdout.write(f'Enviando desde {settings.DEFAULT_FROM_EMAIL} hacia {destino}...')
        try:
            enviados = send_mail(
                subject='Prueba de correo - ElectroX',
                message='¡Hola! Si lees esto, ElectroX ya puede enviar correos (por ejemplo, para recuperar contraseñas).',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[destino],
            )
        except smtplib.SMTPAuthenticationError:
            raise CommandError(
                'Gmail rechazó el usuario o la contraseña.\n'
                '  - EMAIL_HOST_PASSWORD debe ser una CONTRASEÑA DE APLICACIÓN (16 letras),\n'
                '    no tu contraseña normal: https://myaccount.google.com/apppasswords\n'
                '  - La cuenta debe tener activada la verificación en dos pasos.\n'
                '  - EMAIL_HOST_USER debe ser el mismo Gmail donde creaste la contraseña.'
            )
        except (smtplib.SMTPException, socket.error) as error:
            raise CommandError(f'No se pudo conectar con el servidor de correo: {error}\n¿Hay internet?')

        if enviados:
            self.stdout.write(self.style.SUCCESS(f'Correo enviado ({enviados}). Revisa la bandeja de {destino} (y Spam).'))
