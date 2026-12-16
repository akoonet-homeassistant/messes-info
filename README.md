<p align="center"><img src="custom_components/messesinfo/brand/icon@2x.png" width="128" alt="Messes Info"></p>

# Messes Info pour Home Assistant

[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://hacs.xyz/)
![Version](https://img.shields.io/github/v/release/akoonet-homeassistant/messes-info)

🇫🇷 [Français](#-français) · 🇬🇧 [English](#-english)

---

## 🇫🇷 Français

Intégration **non officielle** qui affiche dans Home Assistant les horaires de messes publiés sur [messes.info](https://messes.info).

Deux façons de l'utiliser (vous pouvez en ajouter autant que vous voulez) :

| Mode | Principe |
|---|---|
| **Ma paroisse** | Vous cherchez votre paroisse (commune, code postal, nom d'église) et la choisissez dans la liste. Seules les célébrations de ses lieux de culte sont gardées. |
| **Autour d'une personne** | Vous choisissez une personne (`person`), un traceur (`device_tracker`) ou une zone, et un rayon. Les horaires sont cherchés autour de sa position et **mis à jour quand elle se déplace**. |

### Installation

Messes Info est dans les dépôts **HACS / Marketplace par défaut**.

[![Ouvrir dans HACS / Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=akoonet-homeassistant&repository=messes-info&category=integration)

1. Cliquez sur le bouton ci-dessus, ou recherchez **Messes Info** dans **HACS / Marketplace**.
2. Cliquez sur **Télécharger**, puis redémarrez Home Assistant.
3. **Paramètres → Appareils et services → Ajouter une intégration → Messes Info**.

L'icône de l'intégration s'affiche à partir de Home Assistant 2026.3.

### Configuration

**Ma paroisse** : tapez une recherche comme sur le site (`Vernaison`, `69390`, `.fr 69 Lyon`), puis choisissez la paroisse. Le nombre entre parenthèses est le nombre de lieux de culte trouvés.

**Autour d'une personne** : choisissez l'entité, le rayon (0,5 à 50 km), le nombre de jours. Une nouvelle recherche est lancée quand la personne s'est déplacée de plus de 1 km (réglable), au plus une fois toutes les 5 minutes.

**Options** (bouton *Configurer*) : nombre de jours (1 à 14), toutes les célébrations (adoration, confessions…), intervalle d'actualisation (1 à 24 h), nombre de capteurs « Messe N » (0 à 10), heures à suivre (par exemple `18:30`, 6 maximum), rayon et seuil de déplacement en mode « Autour ».

### Entités

| Entité | Type | Mode | Contenu |
|---|---|---|---|
| Messes | `calendar` | les deux | Toutes les célébrations de la période (lieu, paroisse, distance) |
| Prochaine messe | `sensor` (horodatage) | les deux | Début de la prochaine messe ; attributs : titre, église, adresse, ville, code postal, paroisse, distance, coordonnées |
| Église de la prochaine messe | `sensor` | les deux | Nom de l'église |
| Prochaine messe dominicale | `sensor` (horodatage) | les deux | Prochaine messe du dimanche ou du samedi à partir de 17 h |
| Messes à venir | `sensor` | les deux | Nombre de messes ; attribut `messes` : les 20 prochaines |
| Messe de 18h30 (une par heure suivie) | `sensor` (horodatage) | les deux | Prochaine messe à l'heure choisie dans l'option « Heures à suivre » ; mêmes attributs que « Messe N » |
| Messe 1 … Messe N | `sensor` (horodatage) | les deux | La 1re, 2e… messe à venir (5 par défaut, 0 à 10 dans les options) ; attributs : église, adresse, ville, code postal, titre, paroisse, distance, coordonnées |
| Église la plus proche | `sensor` | Autour | Nom, adresse, ville, code postal, paroisse, coordonnées |
| Distance de l'église la plus proche | `sensor` (km) | Autour | Distance à vol d'oiseau |
| Actualiser | `button` | les deux | Relance la recherche |

### Actions

- `messesinfo.rechercher` : recherche libre, renvoie une réponse (`recherche`, `date`, `toutes_celebrations`, `limite`).
- `messesinfo.actualiser` : actualise toutes les entrées.

```yaml
action: messesinfo.rechercher
data:
  recherche: ".fr 69390 Vernaison"
  date: "2026-12-06"
  limite: 10
response_variable: resultat
```

### Exemples

Carte (Markdown) des prochaines messes :

```yaml
type: markdown
title: Prochaines messes
content: >-
  {% for m in state_attr('sensor.ma_paroisse_messes_a_venir', 'messes')[:8] %}
  **{{ as_timestamp(m.debut) | timestamp_custom('%a %d/%m %H:%M') }}** — {{ m.eglise }}
  {%- if m.distance_km is defined %} ({{ m.distance_km }} km){% endif %}  
  <small>{{ m.titre }} · {{ m.adresse }}</small>

  {% else %}
  Aucune messe prévue sur la période.
  {% endfor %}
```

Badge de la prochaine messe (église + délai) :

```yaml
type: entity
entity: sensor.ma_paroisse_messe_1
icon: mdi:church
state_content:
  - eglise
  - ville
  - state
```

Badge de la messe de 18h30, visible le samedi de 17 h à 18 h (option « Heures à suivre » = `18:30`) :

```yaml
type: entity
entity: sensor.ma_paroisse_messe_de_18h30
icon: mdi:church
show_name: false
state_content:
  - state
  - ville
time_format: time
visibility:
  - condition: time
    after: "17:00:00"
    before: "18:00:00"
    weekdays:
      - sat
```

Les capteurs « Prochaine messe », « Messe N » et « Messe de … » passent à la messe suivante dès qu'une messe commence, sans attendre l'actualisation suivante. Les heures sont celles de messes.info (heure de Paris).

Notification une heure avant chaque messe :

```yaml
alias: Rappel messe
triggers:
  - trigger: calendar
    event: start
    entity_id: calendar.ma_paroisse_messes
    offset: "-1:00:00"
actions:
  - action: notify.notify
    data:
      title: "{{ trigger.calendar_event.summary }}"
      message: >-
        À {{ as_timestamp(trigger.calendar_event.start) | timestamp_custom('%H:%M') }},
        {{ trigger.calendar_event.location }}
mode: queued
```

### Confidentialité et limites

- La position envoyée à messes.info est **arrondie à environ 100 m**, et uniquement en **HTTPS**.
- messes.info n'a pas d'API publique documentée : l'intégration utilise celle du site. Si le site change, l'intégration peut cesser de fonctionner jusqu'à une mise à jour.
- Les horaires sont ceux saisis par les paroisses : en cas de doute, vérifiez sur [messes.info](https://messes.info).
- Projet indépendant, sans lien avec messes.info ni la Conférence des évêques de France.

---

## 🇬🇧 English

**Unofficial** integration that shows mass times published on [messes.info](https://messes.info) (France) in Home Assistant.

Two ways to use it (add as many entries as you like):

| Mode | How it works |
|---|---|
| **My parish** | Search for your parish (town, postal code, church name) and pick it from the list. Only celebrations at its places of worship are kept. |
| **Around a person** | Pick a person, a device tracker or a zone, and a radius. Mass times are searched around its location and **refreshed when it moves**. |

### Installation

Messes Info is in the **HACS / Marketplace default** repositories.

[![Open in HACS / Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=akoonet-homeassistant&repository=messes-info&category=integration)

1. Click the button above, or search for **Messes Info** in **HACS / Marketplace**.
2. Click **Download**, then restart Home Assistant.
3. **Settings → Devices & services → Add integration → Messes Info**.

The integration icon is shown from Home Assistant 2026.3 onwards.

### Configuration

**My parish**: type a search as on the website (`Vernaison`, `69390`, `.fr 69 Lyon`), then choose the parish. The number in brackets is the number of places of worship found.

**Around a person**: choose the entity, the radius (0.5 to 50 km) and the number of days. A new search runs when the person has moved more than 1 km (adjustable), at most once every 5 minutes.

**Options** (*Configure* button): number of days (1 to 14), all celebrations (adoration, confession…), refresh interval (1 to 24 h), number of "Mass N" sensors (0 to 10), times to follow (for example `18:30`, 6 at most), radius and movement threshold in "Around" mode.

### Entities

| Entity | Type | Mode | Content |
|---|---|---|---|
| Masses | `calendar` | both | Every celebration in the period (place, parish, distance) |
| Next mass | `sensor` (timestamp) | both | Start of the next mass; attributes: title, church, address, town, postal code, parish, distance, coordinates |
| Next mass church | `sensor` | both | Church name |
| Next Sunday mass | `sensor` (timestamp) | both | Next mass on Sunday, or Saturday from 5 pm |
| Upcoming masses | `sensor` | both | Number of masses; `messes` attribute: the next 20 |
| Mass at 18h30 (one per followed time) | `sensor` (timestamp) | both | Next mass at the time chosen in the "Times to follow" option; same attributes as "Mass N" |
| Mass 1 … Mass N | `sensor` (timestamp) | both | 1st, 2nd… upcoming mass (5 by default, 0 to 10 in the options); attributes: church, address, town, postal code, title, parish, distance, coordinates |
| Nearest church | `sensor` | Around | Name, address, town, postal code, parish, coordinates |
| Nearest church distance | `sensor` (km) | Around | Straight-line distance |
| Refresh | `button` | both | Runs the search again |

### Actions

- `messesinfo.rechercher`: free search that returns a response (`recherche`, `date`, `toutes_celebrations`, `limite`).
- `messesinfo.actualiser`: refreshes every entry.

The YAML examples above (Markdown card, reminder automation) work the same way; entity IDs follow your Home Assistant language (for example `sensor.my_parish_upcoming_masses` in English).

### Privacy and limits

- The location sent to messes.info is **rounded to about 100 m**, and sent over **HTTPS** only.
- messes.info has no documented public API: the integration uses the website's own. If the site changes, the integration may stop working until it is updated.
- Times are entered by the parishes themselves: check [messes.info](https://messes.info) if in doubt.
- Independent project, not affiliated with messes.info or the French Bishops' Conference.

## Licence / License

MIT
