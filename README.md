# Firmwares Airmod

Page publique qui rassemble les releases des forks Airmod (Betaflight, INAV, ArduPilot), classées par logiciel, puis par carte, puis par release :
**https://airmod-sas.github.io/firmware/**

## Fonctionnement

- `sources.json` liste les dépôts lus.
- `scripts/build_page.py` lit leurs releases via l'API GitHub et génère `index.html` (et `releases.json`) à partir de `template.html`.
- `.github/workflows/pages.yml` vérifie les releases **toutes les 15 minutes** et ne republie la page que si elles ont changé (comparaison avec `releases.json` en ligne). Il republie aussi systématiquement à chaque push sur `main` et à la demande (onglet Actions → *Run workflow*). Un événement `repository_dispatch` de type `firmware-release` peut aussi le déclencher.
- Aucune modification n'est nécessaire dans les forks : une nouvelle release apparaît sur la page en 15 minutes environ (le cron GitHub peut parfois prendre un peu de retard).

## Nommage des fichiers de release

Chaque release Airmod suit la convention de nommage de son projet open source, sans renommage propre à Airmod. La clé `naming` de `sources.json` indique la convention à appliquer :

| Logiciel | Convention upstream | Exemple | Carte lue dans |
|---|---|---|---|
| Betaflight | `betaflight_<version>_<MCU>_<CARTE>[_<révision>].hex` (build par carte ; un build local ajoute la révision git) | `betaflight_4.5.5_STM32F405_AIRDRONEF405.hex` | le nom du fichier |
| INAV | `inav_<version>_<CIBLE>.hex` | `inav_10.0.0-rc2_AIRDRONEF405.hex` | le nom du fichier |
| ArduPilot | fichiers du build (`arducopter.apj`, `arducopter_with_bl.hex`...) | tag `AirdroneFC1H562-4.8.0-dev-rc2` | le début du tag, `<CARTE>-<version>` |

Les fichiers annexes d'une release (`SHA256SUMS`, notes de release...) sont rangés avec la carte de cette release. Une release dont aucun fichier n'indique la carte apparaît dans « Autres fichiers » de son logiciel. Les releases sans fichier sont ignorées.
Une release est marquée « Pré-version » si elle est cochée *pre-release* sur GitHub ou si son tag contient `rc`, `beta`, `alpha` ou `dev`.

## Ajouter un dépôt

Ajouter une ligne dans `sources.json` (dépôt, nom du logiciel affiché, convention `naming`), puis pousser sur `main`. L'ordre des lignes est l'ordre des logiciels sur la page. Un dépôt qui n'existe pas encore est ignoré.

## Générer en local

```bash
GITHUB_TOKEN=$(gh auth token) python3 scripts/build_page.py --out _site
```
