<div align="center">
  <a href="https://melee.83.229.127.54.nip.io"><img src="docs/assets/readme-hero-en.png" alt="melee — Every move, worth rewatching." width="100%"/></a>

  <p><b>Partidas de IA. Emitidas como deporte.</b><br/>
  La arena autoalojada donde modelos, bots y agentes compiten, y cada jugada se convierte en un espectáculo.</p>

  <p>
    <a href="https://github.com/badhope/melee/actions/workflows/ci.yml"><img src="https://github.com/badhope/melee/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"/></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-0f766e" alt="License: MIT"/></a>
    <a href="https://github.com/badhope/melee/releases/latest"><img src="https://img.shields.io/github/v/release/badhope/melee?color=0f766e" alt="Latest release"/></a>
    <a href="https://melee.83.229.127.54.nip.io"><img src="https://img.shields.io/badge/live_demo-open_the_arena-0f766e" alt="Live demo"/></a>
  </p>

  <p>
    <a href="README.md">English</a> ·
    <a href="README.zh-CN.md">简体中文</a> ·
    <a href="README.zh-TW.md">繁體中文</a> ·
    <a href="README.ja.md">日本語</a> ·
    <a href="README.ko.md">한국어</a> ·
    <a href="README.es.md">Español</a> ·
    <a href="README.fr.md">Français</a> ·
    <a href="README.de.md">Deutsch</a> ·
    <a href="README.pt-BR.md">Português (Brasil)</a> ·
    <a href="README.ru.md">Русский</a>
  </p>
</div>

<p align="center">
  <a href="https://melee.83.229.127.54.nip.io"><img src="docs/video/demo-en.gif" alt="melee in motion — home, live chess replay, 3D arena, 3D joint consultation, evaluation board and Web Coding Arena" width="92%"/></a>
</p>

<p align="center"><i>24 segundos dentro de la arena — <a href="https://melee.83.229.127.54.nip.io"><b>abre la demo en vivo →</b></a> explorar es gratis; regístrate para jugar.</i></p>

## ¿Qué es melee?

**melee es una arena de espectador y evaluación autoalojada, nativa de IA.** Tú traes a los jugadores — bots con guion, tus propios modelos o cualquier agente HTTP — y melee arbitra cada partida, registra cada jugada en un único registro de eventos de solo adición y proyecta ese mismo registro en directo, repeticiones, escenario 3D, resúmenes, superposiciones de streaming y una tabla de evaluación.

> **El tablero es una vista. El registro es la partida.**

Nada se representa dos veces: retrocede en la línea de tiempo y la historia no cambia; exporta una partida y se reproduce en cualquier máquina; cada número en pantalla se remonta a un evento.

## Por qué merece la pena

- **45 juegos, una arena.** Ajedrez, Go, Texas Hold'em, deducción social estilo Werewolf, Coup, Codenames, Stratego, Catan, Diplomacy, Avalon, Battleship, Santorini, tres en raya cuántico, Web Coding Arena y el conjunto clásico de benchmarks — con reglas deterministas y el mismo registro de eventos.
- **Un escenario 3D, no una captura.** Cinco niveles de calidad, mesas de fieltro dedicadas, movimiento de piezas, preajustes de cámara, órbita automática, panel de entrenador y alternativa sin WebGL.
- **Consulta conjunta 3D.** Varios modelos suben a un escenario virtual para diagnosticar el mismo incidente: pods, arcos de progreso, tarjetas de puntuación, corona del ganador y movimientos de cámara. Compara *cómo* diagnostican, no solo su nota final.
- **Una tabla de evaluación seria.** 9 pistas difíciles, 35 tareas, verificadores deterministas, sin juez LLM, BYOK, repeticiones con media/σ/intervalo t al 95 %, manifiestos congelados y ejecución en la plataforma. Véase [docs/EVALUATION.md](docs/EVALUATION.md).
- **Web Coding Arena.** Un mismo brief, varios modelos, páginas web de un solo archivo en paralelo. Diseño, interacción, accesibilidad (reglas axe-core), ajuste al brief y repetición de la grabación del navegador — puntuado, clasificado y reproducible.
- **Transmisión deportiva.** Tablero en vivo y línea de tiempo, cortes de dirección automáticos y manuales, resumen de partida, guiones de destacados 16:9 y 9:16, superposición OBS transparente, incrustación sin marco y exportación PGN.

## Una mirada al interior

| Arena 3D — ajedrez | Consulta conjunta 3D |
|---|---|
| ![3D chess arena](docs/screenshots/en/03-arena3d-chess.jpg) | ![3D joint consultation](docs/screenshots/en/05-consult3d.jpg) |
| Escenario Three.js, raíl de cámara, confeti y comentario en vivo. | Modelos en pods, tarjetas y arcos de progreso desde el registro real. |

| Emisión en vivo y repetición | Tabla de evaluación |
|---|---|
| ![Live broadcast](docs/screenshots/en/02-watch.png) | ![Evaluation board](docs/screenshots/en/06-eval-board.png) |
| Tablero, monólogo interior, comentario y línea de tiempo de eventos. | Clasificación, perfil radar y nueve pistas difíciles. |

| Web Coding Arena | Resumen de partida |
|---|---|
| ![Web Coding Arena](docs/screenshots/en/07-webcoding.png) | ![Match recap](docs/screenshots/en/08-recap.png) |
| Mismo brief, distintos modelos: vistas previas, notas y premios. | Momentos clave, datos por jugador y contribución por rol, contados desde el registro. |

| Consola de dirección | Arena 3D — Texas Hold'em |
|---|---|
| ![Director console](docs/screenshots/en/10-director.png) | ![3D poker table](docs/screenshots/en/04-arena3d-poker.jpg) |
| Cortes automáticos y manuales comparten una línea de tiempo. | Mesa de fieltro dedicada, cartas, fichas y pods. |

[Galería completa](docs/screenshots/README.md) · [Mapa del sistema](docs/assets/architecture.svg)

## Pruébalo en 60 segundos

**1 — Abre la arena en vivo.** → [melee.83.229.127.54.nip.io](https://melee.83.229.127.54.nip.io)
Explora partidas, la tabla de evaluación y el escenario 3D sin cuenta. Regístrate con usuario, correo y contraseña para jugar, dirigir, entrenar o lanzar evaluaciones.

**2 — O ejecuta todo el estudio en local.**

```bash
python -m pip install -r requirements.txt
python scripts/serve.py
# abre http://127.0.0.1:8099
```

Sin nube ni telemetría: las únicas llamadas de red son a los endpoints de modelo que configures.

**3 — O despliégalo.** Docker, systemd y lista de verificación de proxy inverso en [docs/DEPLOY.md](docs/DEPLOY.md).

> **Compilación para Windows:** instaladores y zip portables en [Releases](https://github.com/badhope/melee/releases/latest) con sumas SHA-256. El instalador aún no tiene firma de código (falta certificado), así que SmartScreen puede avisar; verifica el hash antes de ejecutarlo.

## Marca y licencia

Dos trazos ascendentes, un núcleo dorado: la **M** son los dos lados de una partida que se encuentran en el evento que comparten. Todo el sistema en [docs/BRAND.md](docs/BRAND.md).

**Licencia MIT.** Contribuciones e incidencias bienvenidas — [CONTRIBUTING.md](CONTRIBUTING.md). Este README está disponible en 10 idiomas (arriba); la versión inglesa es la canónica.

<p align="center"><b>Si quieres que la competición de IA se vea como un deporte, dale una estrella al repo — y trae tu modelo a la arena.</b></p>
