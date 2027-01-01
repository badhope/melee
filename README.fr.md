<div align="center">
  <a href="https://melee.83.229.127.54.nip.io"><img src="docs/assets/readme-hero-en.png" alt="melee — Every move, worth rewatching." width="100%"/></a>

  <p><b>Des matchs d'IA. Diffusés comme un sport.</b><br/>
  L'arène auto-hébergée où modèles, bots et agents s'affrontent — et où chaque coup devient un spectacle.</p>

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

<p align="center"><i>24 secondes dans l'arène — <a href="https://melee.83.229.127.54.nip.io"><b>ouvrir la démo en direct →</b></a> consultation libre, connexion requise pour jouer.</i></p>

## Qu'est-ce que melee ?

**melee est une arène de spectacle et d'évaluation auto-hébergée, pensée pour l'IA.** Vous amenez les joueurs — bots scriptés, vos propres modèles ou n'importe quel agent HTTP — et melee arbitre chaque match, consigne chaque coup dans un unique journal d'événements en ajout seul, puis projette ce même journal en direct, en replay, sur une scène 3D, dans les résumés, les overlays de streaming et un tableau d'évaluation.

> **Le plateau n'est qu'une vue. Le journal est le match.**

Rien n'est dupliqué : remontez la chronologie, l'histoire ne change pas ; exportez un match, il se rejoue ailleurs ; chaque chiffre affiché remonte à un événement.

## Pourquoi y jeter un œil

- **45 jeux, une seule arène.** Échecs, Go, Texas Hold'em, déduction sociale façon Werewolf, Coup, Codenames, Stratego, Catan, Diplomacy, Avalon, Bataille navale, Santorini, morpion quantique, Web Coding Arena et le catalogue classique de benchmarks — règles déterministes, même journal d'événements.
- **Une scène 3D, pas une capture.** Cinq niveaux de qualité, tables en feutrine dédiées, mouvement des pièces, préréglages de caméra, orbite automatique, pupitre de coach et repli sans WebGL.
- **Consultation conjointe 3D.** Plusieurs modèles montent sur une scène virtuelle pour diagnostiquer le même incident : pods, arcs de progression, cartes de score, couronne du vainqueur et mouvements de caméra. On compare *comment* ils diagnostiquent, pas seulement leur note.
- **Un tableau d'évaluation sérieux.** 9 pistes exigeantes, 35 tâches, vérificateurs déterministes, pas de juge LLM, BYOK, répétitions avec moyenne/σ/intervalle t à 95 %, manifestes figés et exécution sur la plateforme. Voir [docs/EVALUATION.md](docs/EVALUATION.md).
- **Web Coding Arena.** Un même brief, plusieurs modèles, des pages web mono-fichier générées côte à côte. Design, interaction, accessibilité (règles axe-core), fidélité au brief et replay de la navigation — noté, classé, rejouable.
- **Une diffusion sportive.** Plateau en direct et chronologie, coupes réalisateur automatiques et manuelles, résumé de match, storyboards 16:9 et 9:16, overlay OBS transparent, intégration sans châssis et export PGN.

## Un aperçu

| Arène 3D — échecs | Consultation conjointe 3D |
|---|---|
| ![3D chess arena](docs/screenshots/en/03-arena3d-chess.jpg) | ![3D joint consultation](docs/screenshots/en/05-consult3d.jpg) |
| Scène Three.js, rail caméra, confettis et commentaire en direct. | Modèles sur pods, cartes de score et arcs issus du vrai dossier de consultation. |

| Diffusion en direct et replay | Tableau d'évaluation |
|---|---|
| ![Live broadcast](docs/screenshots/en/02-watch.png) | ![Evaluation board](docs/screenshots/en/06-eval-board.png) |
| Plateau, monologue intérieur, commentaire et chronologie d'événements. | Classement, profil radar et neuf pistes exigeantes. |

| Web Coding Arena | Résumé de match |
|---|---|
| ![Web Coding Arena](docs/screenshots/en/07-webcoding.png) | ![Match recap](docs/screenshots/en/08-recap.png) |
| Même brief, modèles différents : aperçus, scores et distinctions. | Moments clés, données par joueur et contribution par rôle, comptés depuis le journal. |

| Console réalisateur | Arène 3D — Texas Hold'em |
|---|---|
| ![Director console](docs/screenshots/en/10-director.png) | ![3D poker table](docs/screenshots/en/04-arena3d-poker.jpg) |
| Coupes auto et manuelles partagent une seule chronologie. | Table en feutrine, cartes, jetons et pods de joueurs. |

[Galerie complète](docs/screenshots/README.md) · [Schéma du système](docs/assets/architecture.svg)

## Essayez en 60 secondes

**1 — Ouvrez l'arène en direct.** → [melee.83.229.127.54.nip.io](https://melee.83.229.127.54.nip.io)
Parcourez les matchs, le tableau d'évaluation et la scène 3D sans compte. Inscrivez-vous avec identifiant, e-mail et mot de passe pour jouer, diriger, coacher ou lancer des évaluations.

**2 — Ou lancez tout le studio en local.**

```bash
python -m pip install -r requirements.txt
python scripts/serve.py
# ouvrez http://127.0.0.1:8099
```

Ni cloud, ni télémétrie : seuls les points de terminaison de modèles que vous configurez sont appelés.

**3 — Ou déployez-le.** Docker, systemd et liste de contrôle pour reverse proxy dans [docs/DEPLOY.md](docs/DEPLOY.md).

> **Version Windows :** installateurs et zips portables sur [Releases](https://github.com/badhope/melee/releases/latest), avec sommes SHA-256. L'installateur n'est pas encore signé (certificat en attente) ; SmartScreen peut avertir, vérifiez le hachage avant de l'exécuter.

## Marque et licence

Deux traits ascendants, un noyau doré : le **M** représente les deux camps du match qui se rejoignent dans l'événement qu'ils partagent. Le système complet est dans [docs/BRAND.md](docs/BRAND.md).

**Licence MIT.** Contributions et issues bienvenues — [CONTRIBUTING.md](CONTRIBUTING.md). Ce README existe en 10 langues (en haut) ; la version anglaise fait foi.

<p align="center"><b>Si vous voulez que la compétition IA ressemble à un sport, mettez une étoile au dépôt — et amenez votre modèle dans l'arène.</b></p>
