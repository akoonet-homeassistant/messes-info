# Messes Info 2026.12.4

## 🇫🇷 Nouveautés

- **Option « Heures à suivre »** (bouton Configurer) : une ou plusieurs heures, par exemple `18:30` ou `10h30, 18h30` (6 maximum). Pour chacune, un capteur **« Messe de 18h30 »** donne la prochaine messe à cette heure, avec les mêmes attributs que « Messe N » (`eglise`, `ville`, `code_postal`, `adresse`, `titre`, `paroisse`…). Les capteurs des heures retirées sont supprimés.
- README : nouvelle entité et exemple de badge visible le samedi de 17 h à 18 h.

## 🐞 Corrections

- Les capteurs « Prochaine messe », « Église de la prochaine messe », « Prochaine messe dominicale », « Messes à venir », « Messe N » et le calendrier passent à la messe suivante **dès qu'une messe commence**. Avant, ils attendaient la prochaine actualisation (jusqu'à 6 h par défaut). Aucun appel supplémentaire n'est fait à messes.info.
- Les heures de messe sont comparées en **heure de Paris** (celle de messes.info), même si Home Assistant est réglé sur un autre fuseau. Cela concerne « Prochaine messe dominicale » et « Messe de … ».

## 🇬🇧 What's new

- **"Times to follow" option** (Configure button): one or more times, for example `18:30` or `10h30, 18h30` (6 at most). For each one, a **"Mass at 18h30"** sensor gives the next mass at that time, with the same attributes as "Mass N" (`eglise`, `ville`, `code_postal`, `adresse`, `titre`, `paroisse`…). Sensors for removed times are deleted.
- README: new entity and a badge example shown on Saturdays from 5 pm to 6 pm.

## 🐞 Fixes

- "Next mass", "Next mass church", "Next Sunday mass", "Upcoming masses", "Mass N" sensors and the calendar move to the next mass **as soon as a mass starts**. They used to wait for the next refresh (up to 6 h by default). No extra calls are made to messes.info.
- Mass times are compared in **Paris time** (messes.info's time zone), even when Home Assistant uses another time zone. This affects "Next Sunday mass" and "Mass at …".
