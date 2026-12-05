# Messes Info 2026.12.3

## 🇫🇷 Nouveautés

- Capteurs numérotés **« Messe 1 » à « Messe N »** : la 1re, 2e… messe à venir, avec un identifiant fixe et un contenu qui avance tout seul. Pratiques pour les badges et les cartes.
  - Valeur : début de la messe (horodatage, affiché « dans 3 heures »).
  - Attributs : `eglise`, `adresse`, `titre`, `paroisse`, `debut`, `fin`, `distance_km`, `latitude`, `longitude`, `commentaire`.
  - 5 capteurs par défaut, de 0 à 10 dans les options ; les capteurs en trop sont supprimés quand on réduit le nombre.
- README : nouvelle entité et exemple de badge.

## 🇬🇧 What's new

- Numbered sensors **"Mass 1" to "Mass N"**: the 1st, 2nd… upcoming mass, with a fixed ID and content that moves forward on its own. Handy for badges and cards.
  - State: mass start (timestamp, shown as "in 3 hours").
  - Attributes: `eglise`, `adresse`, `titre`, `paroisse`, `debut`, `fin`, `distance_km`, `latitude`, `longitude`, `commentaire`.
  - 5 sensors by default, 0 to 10 in the options; extra sensors are removed when the number is lowered.
- README: new entity and badge example.
