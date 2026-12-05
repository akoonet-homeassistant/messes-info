# Messes Info 2026.12.3

## 🇫🇷 Nouveautés

- Capteurs numérotés **« Messe 1 » à « Messe N »** : la 1re, 2e… messe à venir, avec un identifiant fixe et un contenu qui avance tout seul. Pratiques pour les badges et les cartes.
  - Valeur : début de la messe (horodatage, affiché « dans 3 heures »).
  - Attributs : `eglise`, `adresse`, `ville`, `code_postal`, `titre`, `paroisse`, `debut`, `fin`, `distance_km`, `latitude`, `longitude`, `commentaire`.
  - 5 capteurs par défaut, de 0 à 10 dans les options ; les capteurs en trop sont supprimés quand on réduit le nombre.
- Nouveaux attributs **`ville`** et **`code_postal`** sur tous les capteurs de messe, dans la liste `messes`, dans la réponse de `messesinfo.rechercher` et sur « Église la plus proche ».
- README : nouvelles entités et attributs, exemple de badge (église, ville, délai).

## 🇬🇧 What's new

- Numbered sensors **"Mass 1" to "Mass N"**: the 1st, 2nd… upcoming mass, with a fixed ID and content that moves forward on its own. Handy for badges and cards.
  - State: mass start (timestamp, shown as "in 3 hours").
  - Attributes: `eglise`, `adresse`, `ville`, `code_postal`, `titre`, `paroisse`, `debut`, `fin`, `distance_km`, `latitude`, `longitude`, `commentaire`.
  - 5 sensors by default, 0 to 10 in the options; extra sensors are removed when the number is lowered.
- New **`ville`** (town) and **`code_postal`** (postal code) attributes on every mass sensor, in the `messes` list, in the `messesinfo.rechercher` response and on "Nearest church".
- README: new entities and attributes, badge example (church, town, time).
