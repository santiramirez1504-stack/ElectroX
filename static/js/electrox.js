/* =====================================================================
   ElectroX - Interacciones de la tienda (static/js/electrox.js)
   =====================================================================
   La tienda funciona SIN JavaScript (formularios normales). Este archivo
   solo agrega comodidades:

     1. Menú hamburguesa en celulares.
     2. Botón × para cerrar los mensajes, y que se oculten solos.
     3. REPRODUCTOR GLOBAL: cualquier botón con la clase "boton-play" y
        el atributo data-audio reproduce su audio en la barra fija de
        abajo. Si el botón está dentro de un elemento con [data-lista]
        (una playlist, la biblioteca, una fila de tarjetas), los demás
        botones de esa lista forman la COLA: al terminar una canción
        suena la siguiente, y funcionan los botones ⏮ ⏭.

   Datos que lee de cada botón ▶ (atributos data-*):
     data-audio    URL del audio (muestra o canción completa)
     data-titulo   título de la canción
     data-artista  artista
     data-portada  URL de la portada (puede estar vacía)
     data-url      enlace a la ficha de la canción

   Todo está dentro de una función que se ejecuta sola  (function () {...})();
   para que sus variables no choquen con otras del navegador.
   ===================================================================== */
(function () {
    'use strict';

    // Atajo: $('#id') = document.querySelector('#id')
    const $ = (selector) => document.querySelector(selector);

    /* ---------- 1. Menú hamburguesa ---------- */
    const botonMenu = $('#boton-menu');
    if (botonMenu) {
        botonMenu.addEventListener('click', () => {
            // toggle agrega la clase si no está y la quita si está; devuelve el nuevo estado
            const abierto = document.body.classList.toggle('menu-abierto');
            botonMenu.setAttribute('aria-expanded', abierto);
        });
    }

    /* ---------- 2. Mensajes ---------- */
    document.querySelectorAll('.mensaje').forEach((mensaje) => {
        const cerrar = () => mensaje.remove();
        mensaje.querySelector('.mensaje-cerrar')?.addEventListener('click', cerrar);
        // Los mensajes de éxito/info desaparecen solos a los 6 s; los errores se quedan.
        if (!mensaje.classList.contains('mensaje-error')) {
            setTimeout(() => mensaje.classList.add('mensaje-saliendo'), 6000);
            setTimeout(cerrar, 6600);
        }
    });

    /* ---------- 3. Reproductor global ---------- */
    const reproductor = $('#reproductor');
    if (!reproductor) return;

    const audio = $('#rep-audio');
    const botonPlay = $('#rep-play');
    const progreso = $('#rep-progreso');
    const volumen = $('#rep-volumen');

    let cola = [];          // Botones ▶ de la lista que se está escuchando
    let indice = -1;        // Posición de la canción actual dentro de la cola

    // 75 segundos -> "1:15"
    const formatoTiempo = (segundos) => {
        if (!isFinite(segundos)) return '0:00';
        const s = Math.floor(segundos);
        return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
    };

    // Marca el botón ▶ que está sonando (cambia su ícono a pausa con CSS).
    const marcarBotones = () => {
        document.querySelectorAll('.boton-play.sonando').forEach((b) => b.classList.remove('sonando'));
        const actual = cola[indice];
        if (actual && !audio.paused) {
            // Puede haber varios botones con el mismo audio (tarjeta y ficha): se marcan todos.
            document.querySelectorAll('.boton-play').forEach((b) => {
                if (b.dataset.audio === actual.dataset.audio) b.classList.add('sonando');
            });
        }
        botonPlay.innerHTML = audio.paused ? '&#9654;' : '&#10074;&#10074;';
    };

    // Carga la canción número i de la cola y la reproduce.
    const reproducir = (i) => {
        if (i < 0 || i >= cola.length) return;
        indice = i;
        const datos = cola[i].dataset;
        audio.src = datos.audio;
        audio.play().catch(() => { /* El navegador puede bloquear el audio; el usuario presiona ▶ otra vez */ });

        $('#rep-titulo').textContent = datos.titulo || 'Canción';
        $('#rep-titulo').href = datos.url || '#';
        $('#rep-artista').textContent = datos.artista || '';
        const portada = $('#rep-portada');
        portada.src = datos.portada || '/static/img/logo.svg';
        reproductor.hidden = false;
        document.body.classList.add('con-reproductor');   // deja espacio abajo para la barra
    };

    // Clic en cualquier botón ▶ de la página (delegación de eventos: un solo
    // "escuchador" en el documento sirve para todos los botones, incluso los nuevos).
    document.addEventListener('click', (evento) => {
        const boton = evento.target.closest('.boton-play');
        if (!boton) return;
        evento.preventDefault();

        // Si es la canción que ya suena: pausar / continuar.
        if (cola[indice] && cola[indice].dataset.audio === boton.dataset.audio) {
            audio.paused ? audio.play() : audio.pause();
            return;
        }
        // Si no, se arma la cola con los botones de su misma lista.
        const lista = boton.closest('[data-lista]');
        cola = lista ? Array.from(lista.querySelectorAll('.boton-play')) : [boton];
        reproducir(cola.indexOf(boton));
    });

    // Botón "Reproducir todo" de playlists/biblioteca: data-reproducir="id de la lista"
    document.querySelectorAll('[data-reproducir]').forEach((boton) => {
        boton.addEventListener('click', () => {
            const lista = document.getElementById(boton.dataset.reproducir);
            cola = lista ? Array.from(lista.querySelectorAll('.boton-play')) : [];
            reproducir(0);
        });
    });

    botonPlay.addEventListener('click', () => (audio.paused ? audio.play() : audio.pause()));
    $('#rep-anterior').addEventListener('click', () => reproducir(indice - 1));
    $('#rep-siguiente').addEventListener('click', () => reproducir(indice + 1));
    $('#rep-cerrar').addEventListener('click', () => {
        audio.pause();
        reproductor.hidden = true;
        document.body.classList.remove('con-reproductor');
    });

    // Eventos del elemento <audio>
    audio.addEventListener('play', marcarBotones);
    audio.addEventListener('pause', marcarBotones);
    audio.addEventListener('loadedmetadata', () => { $('#rep-duracion').textContent = formatoTiempo(audio.duration); });
    audio.addEventListener('timeupdate', () => {
        $('#rep-tiempo').textContent = formatoTiempo(audio.currentTime);
        if (audio.duration) progreso.value = (audio.currentTime / audio.duration) * 100;
    });
    audio.addEventListener('ended', () => {
        if (indice < cola.length - 1) reproducir(indice + 1);   // Siguiente de la cola
        else marcarBotones();
    });

    // Arrastrar la barra de progreso = adelantar o retroceder.
    progreso.addEventListener('input', () => {
        if (audio.duration) audio.currentTime = (progreso.value / 100) * audio.duration;
    });
    audio.volume = volumen.value;
    volumen.addEventListener('input', () => { audio.volume = volumen.value; });
})();
