"""Optional Understat EPL season stats (xG / xA). Falls back gracefully."""

from __future__ import annotations

import ast
import codecs
import re
from dataclasses import dataclass
from typing import Any

import httpx

UNDERSTAT_LEAGUE_URL = "https://understat.com/league/EPL/{season}"


@dataclass(frozen=True, slots=True)
class UnderstatPlayerStats:
    player_name: str
    team_title: str
    xg: float
    xa: float
    goals: float
    assists: float
    minutes: int


@dataclass(frozen=True, slots=True)
class UnderstatPayload:
    season: int
    players: tuple[UnderstatPlayerStats, ...]
    source_note: str


def _decode_js_string(raw: str) -> str:
    """Understat embeds JSON via JSON.parse('\\x7b...') hex escapes."""
    return codecs.decode(raw, "unicode_escape")


def _parse_players_data(html: str) -> list[dict[str, Any]]:
    match = re.search(
        r"var\s+playersData\s*=\s*JSON\.parse\('(.+?)'\)",
        html,
        flags=re.DOTALL,
    )
    if not match:
        return []
    decoded = _decode_js_string(match.group(1))
    data = ast.literal_eval(decoded)
    if not isinstance(data, list):
        return []
    return [row for row in data if isinstance(row, dict)]


def _float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _guess_season() -> int:
    """Understat season label is the calendar year the season starts."""
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    # Aug–Dec → starting year; Jan–Jul → previous year
    return now.year if now.month >= 8 else now.year - 1


def fetch_understat_epl(
    *,
    season: int | None = None,
    timeout: float = 20.0,
    client: httpx.Client | None = None,
) -> UnderstatPayload | None:
    """Fetch Understat EPL player xG/xA. Returns None if unavailable."""
    owns = client is None
    http = client or httpx.Client(
        timeout=timeout,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml",
            "Referer": "https://understat.com/",
        },
        follow_redirects=True,
    )
    seasons = [season] if season is not None else [_guess_season(), _guess_season() - 1]
    try:
        for yr in seasons:
            if yr is None:
                continue
            url = UNDERSTAT_LEAGUE_URL.format(season=yr)
            try:
                response = http.get(url)
            except httpx.HTTPError:
                continue
            if response.status_code >= 400:
                continue
            rows = _parse_players_data(response.text)
            if not rows:
                continue
            players: list[UnderstatPlayerStats] = []
            for row in rows:
                players.append(
                    UnderstatPlayerStats(
                        player_name=str(row.get("player_name") or "").strip(),
                        team_title=str(row.get("team_title") or "").strip(),
                        xg=_float(row.get("xG")),
                        xa=_float(row.get("xA")),
                        goals=_float(row.get("goals")),
                        assists=_float(row.get("assists")),
                        minutes=int(_float(row.get("time"))),
                    )
                )
            if players:
                return UnderstatPayload(
                    season=int(yr),
                    players=tuple(players),
                    source_note=f"Understat EPL {yr}/{yr + 1} season totals",
                )
        return None
    finally:
        if owns:
            http.close()


def _norm_name(value: str) -> str:
    text = value.lower().strip()
    for ch in ("-", "'", ".", " "):
        text = text.replace(ch, "")
    return text


def match_understat(
    *,
    web_name: str,
    first_name: str,
    second_name: str,
    club_name: str,
    understat: UnderstatPayload,
) -> UnderstatPlayerStats | None:
    """Best-effort name match from FPL player → Understat row."""
    candidates = [
        _norm_name(web_name),
        _norm_name(f"{first_name} {second_name}"),
        _norm_name(second_name),
    ]
    club_key = _norm_name(club_name)
    best: UnderstatPlayerStats | None = None
    for row in understat.players:
        row_key = _norm_name(row.player_name)
        if row_key not in candidates and not any(
            c and (c in row_key or row_key in c) for c in candidates if len(c) >= 4
        ):
            continue
        if club_key and club_key not in _norm_name(row.team_title):
            # soft preference — keep scanning for club match
            if best is None:
                best = row
            continue
        return row
    return best
