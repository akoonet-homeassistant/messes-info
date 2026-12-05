# Messes Info 2026.12.2

## 🇫🇷 Nouveautés

- Icône et logo de l'intégration (dossier `brand/`), affichés à partir de Home Assistant 2026.3.
- Catégorie ajoutée au manifest (`productivity_information.calendars_todos`), comme le demande la validation HACS.
- Correction : après un redémarrage de la machine depuis moins de 5 minutes, la nouvelle recherche liée à un déplacement pouvait être retardée à tort.
- Workflow de validation : passage à `actions/checkout@v5` (fin de Node.js 20 sur GitHub Actions).

## 🇬🇧 What's new

- Integration icon and logo (`brand/` folder), shown from Home Assistant 2026.3 onwards.
- Category added to the manifest (`productivity_information.calendars_todos`), as requested by HACS validation.
- Fix: after a host restart less than 5 minutes earlier, the movement-triggered search could be wrongly delayed.
- Validation workflow: moved to `actions/checkout@v5` (Node.js 20 retired on GitHub Actions).
