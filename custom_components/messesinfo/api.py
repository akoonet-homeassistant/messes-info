"""Client de l'API (non documentée) de messes.info.

Le site messes.info s'appuie sur une API GWT RequestFactory. Une recherche
est une chaîne de caractères identique à celle tapée sur le site :

* ``".fr 69390 Vernaison"``         -> commune / code postal
* ``"45.65:4.812"``                 -> autour d'une position (latitude:longitude)
* ``"... 06-12-2026"``              -> limitée à une date (jj-mm-aaaa)
* ``"... all-celebration"``         -> toutes les célébrations (pas seulement les messes)

La réponse mélange des objets « célébration » et des objets « lieu »
(église), reliés par l'identifiant ``localityId``.
"""

from __future__ import annotations

import asyncio
import logging
import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import aiohttp

from .const import (
    API_ENDPOINTS,
    API_FACTORY,
    API_MAX_PARALLEL,
    API_OPERATION,
    API_PAGE_SIZE,
    API_TIMEOUT,
    COORD_PRECISION,
)

_LOGGER = logging.getLogger(__name__)

TZ_PARIS = ZoneInfo("Europe/Paris")
MAX_QUERY_LENGTH = 200
_DEFAULT_DURATION = timedelta(hours=1)
_TIME_RE = re.compile(r"^\s*(\d{1,2})\s*[hH:]\s*(\d{0,2})\s*$")
_DURATION_RE = re.compile(
    r"^\s*(?:(\d{1,2})\s*h)?\s*(\d{1,3})?\s*(?:min|mn|m)?\s*$", re.IGNORECASE
)


class MessesInfoError(Exception):
    """Erreur générique de l'API."""


class MessesInfoConnectionError(MessesInfoError):
    """Le service ne répond pas."""


class MessesInfoResponseError(MessesInfoError):
    """Réponse inattendue du service."""


@dataclass(frozen=True, slots=True)
class Church:
    """Lieu de culte (église, chapelle…)."""

    id: str
    name: str
    address: str
    zipcode: str
    city: str
    latitude: float | None
    longitude: float | None
    community_id: str
    community: str
    community_type: str
    sector: str
    picture: str

    @property
    def full_address(self) -> str:
        """Adresse complète sur une ligne."""
        town = " ".join(p for p in (self.zipcode, self.city.title()) if p)
        return ", ".join(p for p in (self.address, town) if p)


@dataclass(slots=True)
class Mass:
    """Une célébration à une date et une heure données."""

    uid: str
    start: datetime
    end: datetime
    title: str
    comment: str
    church: Church
    distance_km: float | None = field(default=None)

    @property
    def summary(self) -> str:
        """Résumé pour le calendrier."""
        return f"{self.title} – {self.church.name}"

    def as_dict(self) -> dict[str, Any]:
        """Représentation compacte (attributs, réponse de service)."""
        data: dict[str, Any] = {
            "debut": self.start.isoformat(),
            "fin": self.end.isoformat(),
            "titre": self.title,
            "eglise": self.church.name,
            "adresse": self.church.full_address,
            "ville": self.church.city.title(),
            "code_postal": self.church.zipcode,
            "paroisse": self.church.community,
        }
        if self.comment:
            data["commentaire"] = self.comment
        if self.distance_km is not None:
            data["distance_km"] = round(self.distance_km, 1)
        if self.church.latitude is not None and self.church.longitude is not None:
            data["latitude"] = self.church.latitude
            data["longitude"] = self.church.longitude
        return data


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance orthodromique en kilomètres."""
    rlat1, rlat2 = math.radians(lat1), math.radians(lat2)
    dlat = rlat2 - rlat1
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(rlat1) * math.cos(rlat2) * math.sin(dlon / 2) ** 2
    return 6371.0088 * 2 * math.asin(min(1.0, math.sqrt(a)))


def geo_query(latitude: float, longitude: float) -> str:
    """Requête « autour de » ; la position est arrondie (~100 m) avant envoi."""
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Coordonnées invalides")
    return f"{round(latitude, COORD_PRECISION)}:{round(longitude, COORD_PRECISION)}"


def sanitize_query(query: str) -> str:
    """Nettoie une recherche libre (caractères de contrôle, longueur)."""
    cleaned = "".join(ch for ch in str(query) if ch.isprintable())
    cleaned = " ".join(cleaned.split())
    return cleaned[:MAX_QUERY_LENGTH]


def _to_float(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _parse_time(raw: str) -> tuple[int, int]:
    match = _TIME_RE.match(raw or "")
    if not match:
        raise ValueError(f"Heure illisible : {raw!r}")
    hours, minutes = int(match.group(1)), int(match.group(2) or 0)
    if hours > 23 or minutes > 59:
        raise ValueError(f"Heure invalide : {raw!r}")
    return hours, minutes


def parse_duration(raw: str | None) -> timedelta:
    """Convertit « 1h00 », « 1h », « 45min », « 30 » en durée (1 h par défaut)."""
    if not raw:
        return _DEFAULT_DURATION
    match = _DURATION_RE.match(str(raw))
    if not match or not any(match.groups()):
        return _DEFAULT_DURATION
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    duration = timedelta(hours=hours, minutes=minutes)
    if duration <= timedelta(0) or duration > timedelta(hours=12):
        return _DEFAULT_DURATION
    return duration


def _parse_church(props: dict[str, Any]) -> Church:
    return Church(
        id=str(props.get("id") or ""),
        name=str(props.get("name") or "Lieu de culte").strip(),
        address=str(props.get("address") or "").strip(),
        zipcode=str(props.get("zipcode") or "").strip(),
        city=str(props.get("city") or "").strip(),
        latitude=_to_float(props.get("latitude")),
        longitude=_to_float(props.get("longitude")),
        community_id=str(props.get("communityId") or ""),
        community=str(props.get("community") or "").strip(),
        community_type=str(props.get("communityType") or "").strip(),
        sector=str(props.get("sector") or "").strip(),
        picture=str(props.get("picture") or "").strip(),
    )


def _first_text(props: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = props.get(key)
        if isinstance(value, str) and value.strip():
            return " ".join(value.split())
    return ""


def parse_response(payload: Any) -> tuple[list[Mass], dict[str, Church]]:
    """Transforme la réponse brute en célébrations et lieux."""
    if not isinstance(payload, dict):
        raise MessesInfoResponseError("Réponse non JSON-objet")
    statuses = payload.get("S")
    if isinstance(statuses, list) and any(s is not True for s in statuses):
        raise MessesInfoResponseError("Le service a refusé la requête")
    objects = payload.get("O")
    if not isinstance(objects, list):
        return [], {}

    churches: dict[str, Church] = {}
    churches_by_ref: dict[Any, Church] = {}
    raw_masses: list[dict[str, Any]] = []

    for obj in objects:
        if not isinstance(obj, dict):
            continue
        props = obj.get("P")
        if not isinstance(props, dict):
            continue
        if "celebrationInfoId" in props or ("date" in props and "time" in props):
            raw_masses.append(props)
        elif "community" in props or "latitude" in props:
            church = _parse_church(props)
            if church.id:
                churches[church.id] = church
            if "Y" in obj:
                churches_by_ref[obj["Y"]] = church

    masses: list[Mass] = []
    seen: set[str] = set()
    for props in raw_masses:
        church = churches.get(str(props.get("localityId") or ""))
        if church is None:
            ref = props.get("locality")
            if isinstance(ref, dict):
                church = churches_by_ref.get(ref.get("Y"))
        if church is None:
            continue
        if props.get("active") is False or props.get("valid") is False:
            continue
        try:
            day = date.fromisoformat(str(props.get("date")))
            hours, minutes = _parse_time(str(props.get("time")))
        except ValueError as err:
            _LOGGER.debug("Célébration ignorée : %s", err)
            continue
        start = datetime(day.year, day.month, day.day, hours, minutes, tzinfo=TZ_PARIS)
        uid = f"{props.get('id') or props.get('celebrationInfoId')}_{start.isoformat()}"
        if uid in seen:
            continue
        seen.add(uid)
        title = _first_text(props, "title", "type", "celebrationType") or "Messe"
        comment = _first_text(props, "comment", "comments", "info", "description")
        masses.append(
            Mass(
                uid=uid,
                start=start,
                end=start + parse_duration(props.get("length")),
                title=title[:1].upper() + title[1:].lower() if title.isupper() else title,
                comment=comment,
                church=church,
            )
        )
    masses.sort(key=lambda m: (m.start, m.church.name))
    return masses, churches


class MessesInfoClient:
    """Client asynchrone minimaliste."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session
        self._endpoint: str | None = None
        self._semaphore = asyncio.Semaphore(API_MAX_PARALLEL)

    @staticmethod
    def _payload(query: str, page: int, size: int) -> dict[str, Any]:
        return {
            "F": API_FACTORY,
            "I": [
                {
                    "O": API_OPERATION,
                    "P": [query, page, size, 0, None, "", ""],
                    "R": ["listCelebrationTime.locality"],
                }
            ],
        }

    async def _post(self, endpoint: str, payload: dict[str, Any]) -> Any:
        async with asyncio.timeout(API_TIMEOUT):
            async with self._session.post(
                endpoint,
                json=payload,
                headers={"Content-Type": "application/json; charset=UTF-8"},
                allow_redirects=False,
            ) as resp:
                if resp.status != 200:
                    raise MessesInfoConnectionError(f"HTTP {resp.status}")
                return await resp.json(content_type=None)

    async def search(
        self, query: str, *, size: int = API_PAGE_SIZE
    ) -> tuple[list[Mass], dict[str, Church]]:
        """Exécute une recherche brute."""
        query = sanitize_query(query)
        if not query:
            raise ValueError("Recherche vide")
        payload = self._payload(query, 0, max(1, min(size, API_PAGE_SIZE)))
        endpoints = (self._endpoint,) if self._endpoint else API_ENDPOINTS
        last_err: Exception | None = None
        async with self._semaphore:
            for endpoint in endpoints:
                try:
                    data = await self._post(endpoint, payload)
                except (aiohttp.ClientError, TimeoutError, MessesInfoConnectionError) as err:
                    last_err = err
                    _LOGGER.debug("Échec sur %s : %s", endpoint, err)
                    continue
                except ValueError as err:  # JSON invalide
                    last_err = MessesInfoResponseError(str(err))
                    continue
                self._endpoint = endpoint
                return parse_response(data)
        self._endpoint = None
        if isinstance(last_err, MessesInfoResponseError):
            raise last_err
        raise MessesInfoConnectionError(str(last_err) if last_err else "Aucun point d'accès")

    async def masses_for_days(
        self, base_query: str, days: list[date], *, all_celebrations: bool
    ) -> list[Mass]:
        """Célébrations pour une liste de jours (une requête par jour)."""
        suffix = " all-celebration" if all_celebrations else ""

        async def one_day(day: date) -> list[Mass]:
            masses, _ = await self.search(f"{base_query} {day.strftime('%d-%m-%Y')}{suffix}")
            return [m for m in masses if m.start.date() == day]

        results = await asyncio.gather(*(one_day(d) for d in days), return_exceptions=True)
        masses: list[Mass] = []
        errors = [r for r in results if isinstance(r, BaseException)]
        for result in results:
            if not isinstance(result, BaseException):
                masses.extend(result)
        if errors and len(errors) == len(results):
            raise errors[0]  # type: ignore[misc]

        if not masses and not errors:
            # Repli : certaines recherches ne supportent pas le filtre de date.
            fallback, _ = await self.search(f"{base_query}{suffix}")
            wanted = set(days)
            masses = [m for m in fallback if m.start.date() in wanted]

        unique = {m.uid: m for m in masses}
        return sorted(unique.values(), key=lambda m: (m.start, m.church.name))
