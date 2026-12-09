# Firmwares Airmod

Page publique qui rassemble les releases des forks Airmod (Betaflight, ArduPilot), classées par carte :
**https://airmod-sas.github.io/firmware/**

## Fonctionnement

- `sources.json` liste les dépôts lus.
- `scripts/build_page.py` lit leurs releases via l'API GitHub et génère `index.html` (et `releases.json`) à partir de `template.html`.
- `.github/workflows/pages.yml` publie la page sur GitHub Pages : chaque jour, à chaque push sur `main`, à la demande (onglet Actions → *Run workflow*) et sur un événement `repository_dispatch` de type `firmware-release`.

## Nommage des fichiers de release

Pour qu'un fichier soit rangé sous la bonne carte, son nom doit suivre :

```
<firmware>_<version>_<MCU>_<CARTE>[_<suffixe>].<ext>
betaflight_4.5.5_STM32F405_AIRDRONEF405.hex
ardupilot_4.6.0_STM32H743_AIRDRONEH7_copter.apj
```

Les autres fichiers apparaissent dans « Autres fichiers ». Les releases sans fichier sont ignorées.
Une release est marquée « Pré-version » si elle est cochée *pre-release* sur GitHub ou si son tag contient `rc`, `beta`, `alpha` ou `dev`.

## Ajouter un dépôt

Ajouter une ligne dans `sources.json`, puis pousser sur `main`.

## Générer en local

```bash
GITHUB_TOKEN=$(gh auth token) python3 scripts/build_page.py --out _site
```
