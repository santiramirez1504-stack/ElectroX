/* JavaScript de la tienda: menú en celular, cerrar mensajes y el reproductor.
   La tienda funciona sin JS, esto solo la hace más cómoda.
   Cada botón ▶ trae data-audio, data-titulo, data-artista, data-portada y
   data-url. Si está dentro de un data-lista, las demás canciones de esa
   lista suenan después. */
(function () {
    'use strict';

    // atajo para querySelector
    const $ = (selector) => document.querySelector(selector);

    /* 1. Menú hamburguesa */
    const botonMenu = $('#boton-menu');
    if (botonMenu) {
        botonMenu.addEventListener('click', () => {
            // abre o cierra el menú
            const abierto = document.body.classList.toggle('menu-abierto');
            botonMenu.setAttribute('aria-expanded', abierto);
        });
    }

    /* 2. Mensajes */
    document.querySelectorAll('.mensaje').forEach((mensaje) => {
        const cerrar = () => mensaje.remove();
        mensaje.querySelector('.mensaje-cerrar')?.addEventListener('click', cerrar);
        // Se quitan solos a los 6 s, menos los errores
        if (!mensaje.classList.contains('mensaje-error')) {
            setTimeout(() => mensaje.classList.add('mensaje-saliendo'), 6000);
            setTimeout(cerrar, 6600);
        }
    });

    /* 3. Reproductor global */
    const reproductor = $('#reproductor');
    if (!reproductor) return;

    const audio = $('#rep-audio');
    const botonPlay = $('#rep-play');
    const progreso = $('#rep-progreso');
    const volumen = $('#rep-volumen');

    let cola = [];          // canciones de la lista que suena
    let indice = -1;        // cuál está sonando

    // 75 segundos -> "1:15"
    const formatoTiempo = (segundos) => {
        if (!isFinite(segundos)) return '0:00';
        const s = Math.floor(segundos);
        return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
    };

    // Marca los botones ▶ de la canción que suena
    const marcarBotones = () => {
        document.querySelectorAll('.boton-play.sonando').forEach((b) => b.classList.remove('sonando'));
        const actual = cola[indice];
        if (actual && !audio.paused) {
            // (puede haber varios con el mismo audio)
            document.querySelectorAll('.boton-play').forEach((b) => {
                if (b.dataset.audio === actual.dataset.audio) b.classList.add('sonando');
            });
        }
        botonPlay.innerHTML = audio.paused ? '&#9654;' : '&#10074;&#10074;';
    };

    // Pone a sonar la canción i de la cola
    const reproducir = (i) => {
        if (i < 0 || i >= cola.length) return;
        indice = i;
        const datos = cola[i].dataset;
        audio.src = datos.audio;
        audio.play().catch(() => { /* si el navegador lo bloquea toca darle ▶ otra vez */ });

        $('#rep-titulo').textContent = datos.titulo || 'Canción';
        $('#rep-titulo').href = datos.url || '#';
        $('#rep-artista').textContent = datos.artista || '';
        const portada = $('#rep-portada');
        portada.src = datos.portada || '/static/img/logo.svg';
        reproductor.hidden = false;
        document.body.classList.add('con-reproductor');   // deja espacio abajo para la barra
    };

    // Un solo evento en el documento para todos los botones ▶
    document.addEventListener('click', (evento) => {
        const boton = evento.target.closest('.boton-play');
        if (!boton) return;
        evento.preventDefault();

        // Si ya está sonando, pausa o continúa
        if (cola[indice] && cola[indice].dataset.audio === boton.dataset.audio) {
            audio.paused ? audio.play() : audio.pause();
            return;
        }
        // Si no, armo la cola con su lista
        const lista = boton.closest('[data-lista]');
        cola = lista ? Array.from(lista.querySelectorAll('.boton-play')) : [boton];
        reproducir(cola.indexOf(boton));
    });

    // Botón Reproducir todo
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

    // Adelantar o devolver con la barra
    progreso.addEventListener('input', () => {
        if (audio.duration) audio.currentTime = (progreso.value / 100) * audio.duration;
    });
    audio.volume = volumen.value;
    volumen.addEventListener('input', () => { audio.volume = volumen.value; });
})();
