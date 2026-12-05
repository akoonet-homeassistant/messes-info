"""Constantes de l'intégration Messes Info."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "messesinfo"
NAME: Final = "Messes Info"
VERSION: Final = "2026.12.4"

# Points d'accès de l'API GWT RequestFactory utilisée par messes.info.
# Le premier qui répond est mémorisé pour les appels suivants.
API_ENDPOINTS: Final = (
    "https://messes.info/gwtRequest",
    "https://egliseinfo.catholique.fr/gwtRequest",
)
# Volontairement aucun point d'accès en HTTP clair : la position de la personne
# suivie ne doit jamais circuler sans chiffrement.
API_FACTORY: Final = "cef.kephas.shared.request.AppRequestFactory"
# Identifiant (public) de l'opération de recherche de célébrations.
API_OPERATION: Final = "Bzv0wi60qgwcW5aKiRKrtgNaLKo="
API_TIMEOUT: Final = 15
API_PAGE_SIZE: Final = 100
API_MAX_PARALLEL: Final = 3
WEBSITE_URL: Final = "https://messes.info"

# Modes
CONF_MODE: Final = "mode"
MODE_PARISH: Final = "parish"
MODE_AROUND: Final = "around"

# Données de configuration
CONF_QUERY: Final = "query"
CONF_COMMUNITY_ID: Final = "community_id"
CONF_COMMUNITY_NAME: Final = "community_name"
CONF_LATITUDE: Final = "latitude"
CONF_LONGITUDE: Final = "longitude"
CONF_TRACKED_ENTITY: Final = "tracked_entity"
CONF_NAME: Final = "name"

# Options
CONF_RADIUS: Final = "radius"
CONF_DAYS_AHEAD: Final = "days_ahead"
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_ALL_CELEBRATIONS: Final = "all_celebrations"
CONF_MOVE_THRESHOLD: Final = "move_threshold"
CONF_NUMBERED: Final = "numbered_sensors"
CONF_WATCH_TIMES: Final = "watch_times"

DEFAULT_RADIUS: Final = 5.0
DEFAULT_DAYS_AHEAD: Final = 7
DEFAULT_SCAN_INTERVAL: Final = 6  # heures
DEFAULT_ALL_CELEBRATIONS: Final = False
DEFAULT_MOVE_THRESHOLD: Final = 1.0  # km
DEFAULT_NUMBERED: Final = 5
MAX_NUMBERED: Final = 10
MAX_WATCH_TIMES: Final = 6
DEFAULT_PARISH_RADIUS: Final = 25.0  # km, garde-fou autour du centre de la paroisse

MIN_REFRESH_COOLDOWN: Final = 300  # secondes entre deux rafraîchissements dus au déplacement
COORD_PRECISION: Final = 3  # ~100 m : la position envoyée à messes.info est arrondie

ATTR_MASSES: Final = "messes"
MAX_ATTR_MASSES: Final = 20

SERVICE_SEARCH: Final = "rechercher"
SERVICE_REFRESH: Final = "actualiser"
