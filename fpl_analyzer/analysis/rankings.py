"""Player rankings by position and overall FPL points."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fpl_analyzer.data.fixtures import Fixture, parse_fixtures
from fpl_analyzer.data.players import Player, Position, parse_players
from fpl_analyzer.data.teams import Team, parse_teams
from fpl_analyzer.data.understat import (
    UnderstatPayload,
    fetch_understat_epl,
    match_understat,
)

BLANK_GAMEWEEK = "XXX"
OVERALL_MIN_POINTS = 10
OVERALL_HORIZON = 5


@dataclass(frozen=True, slots=True)
class RankingRow:
    rank: int
    element_id: int
    player: str
    club: str
    position: str
    metric: float
    metric_label: str
    secondary: float | None
    secondary_label: str | None
    clean_sheets: int | None
    total_points: int
    source: str


@dataclass(frozen=True, slots=True)
class PositionRankings:
    position: Position
    title: str
    metric_help: str
    source_note: str
    rows: tuple[RankingRow, ...]


@dataclass(frozen=True, slots=True)
class OverallPointsRow:
    rank: int
    element_id: int
    player: str
    position: str
    club: str
    total_points: int
    opponents: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class OverallPointsRanking:
    title: str
    metric_help: str
    source_note: str
    gameweeks: tuple[int, ...]
    min_points: int
    rows: tuple[OverallPointsRow, ...]


@dataclass(frozen=True, slots=True)
class RankingsBundle:
    mid_fwd: PositionRankings
    defence: PositionRankings
    goalkeepers: PositionRankings
    overall_points: OverallPointsRanking
    overall_source_note: str


def next_upcoming_gameweeks(
    bootstrap: dict[str, Any],
    *,
    horizon: int = OVERALL_HORIZON,
) -> tuple[int, ...]:
    """Next unfinished gameweeks from the current FPL event state."""
    events = list(bootstrap.get("events") or [])
    events.sort(key=lambda row: int(row["id"]))
    upcoming: list[int] = []
    for event in events:
        if event.get("finished"):
            continue
        upcoming.append(int(event["id"]))
        if len(upcoming) >= horizon:
            break
    return tuple(upcoming)


def _opponent_label(short_name: str, *, is_home: bool) -> str:
    side = "H" if is_home else "A"
    return f"{short_name} ({side})"


def _opponents_for_club(
    fixtures: list[Fixture],
    teams: dict[int, Team],
    team_id: int,
    event_id: int,
) -> str:
    labels: list[tuple[str, str]] = []
    for fx in fixtures:
        if fx.event != event_id:
            continue
        if fx.team_h == team_id:
            opp = _club(teams, fx.team_a)
            labels.append((fx.kickoff_time or "", _opponent_label(opp.short_name, is_home=True)))
        elif fx.team_a == team_id:
            opp = _club(teams, fx.team_h)
            labels.append((fx.kickoff_time or "", _opponent_label(opp.short_name, is_home=False)))
    if not labels:
        return BLANK_GAMEWEEK
    labels.sort(key=lambda item: item[0])
    return " / ".join(label for _, label in labels)


def build_overall_points_ranking(
    bootstrap: dict[str, Any],
    fixtures: list[dict[str, Any]] | list[Fixture] | None = None,
    *,
    min_points: int = OVERALL_MIN_POINTS,
    horizon: int = OVERALL_HORIZON,
) -> OverallPointsRanking:
    players = parse_players(bootstrap)
    teams = parse_teams(bootstrap)
    parsed = _as_fixtures(fixtures)
    gameweeks = next_upcoming_gameweeks(bootstrap, horizon=horizon)

    eligible = [
        player
        for player in players.values()
        if player.total_points >= min_points
    ]
    eligible.sort(
        key=lambda player: (-player.total_points, player.web_name.lower(), player.id)
    )

    rows: list[OverallPointsRow] = []
    for i, player in enumerate(eligible, start=1):
        club = _club(teams, player.team_id)
        opponents = tuple(
            _opponents_for_club(parsed, teams, player.team_id, gw)
            for gw in gameweeks
        )
        rows.append(
            OverallPointsRow(
                rank=i,
                element_id=player.id,
                player=player.web_name,
                position=player.element_type.short_name,
                club=club.short_name,
                total_points=player.total_points,
                opponents=opponents,
            )
        )

    gw_note = (
        f"GW{gameweeks[0]}–GW{gameweeks[-1]}"
        if len(gameweeks) >= 2
        else (f"GW{gameweeks[0]}" if gameweeks else "no upcoming gameweeks")
    )
    return OverallPointsRanking(
        title="Overall — total FPL points",
        metric_help=(
            f"Every player with {min_points}+ season points, ranked by total FPL "
            f"points so far. Next {horizon} gameweeks: {gw_note}. "
            f"{BLANK_GAMEWEEK} means the club has no fixture that gameweek. "
            "A double gameweek lists both opponents."
        ),
        source_note="FPL bootstrap total_points + official fixtures",
        gameweeks=gameweeks,
        min_points=min_points,
        rows=tuple(rows),
    )


def _as_fixtures(
    fixtures: list[dict[str, Any]] | list[Fixture] | None,
) -> list[Fixture]:
    if not fixtures:
        return []
    parsed: list[Fixture] = []
    raw_rows: list[dict[str, Any]] = []
    for item in fixtures:
        if isinstance(item, Fixture):
            parsed.append(item)
        else:
            raw_rows.append(item)
    if raw_rows:
        parsed.extend(parse_fixtures(raw_rows))
    return parsed


def _club(teams: dict[int, Team], team_id: int) -> Team:
    return teams.get(team_id) or Team(id=team_id, name="?", short_name="?", code=0)


def build_rankings(
    bootstrap: dict[str, Any],
    *,
    fixtures: list[dict[str, Any]] | list[Fixture] | None = None,
    understat: UnderstatPayload | None = None,
    try_understat: bool = True,
) -> RankingsBundle:
    players = parse_players(bootstrap)
    teams = parse_teams(bootstrap)
    us = understat
    if us is None and try_understat:
        us = fetch_understat_epl()

    mid_fwd_rows: list[tuple[float, RankingRow]] = []
    def_rows: list[tuple[float, RankingRow]] = []
    gkp_rows: list[tuple[float, RankingRow]] = []

    used_understat = False
    used_fpl = False

    for player in players.values():
        club = _club(teams, player.team_id)
        us_row = (
            match_understat(
                web_name=player.web_name,
                first_name=player.first_name,
                second_name=player.second_name,
                club_name=club.name,
                understat=us,
            )
            if us is not None
            else None
        )

        if player.element_type in (Position.MID, Position.FWD):
            if us_row is not None:
                metric = us_row.xg
                label = "Understat xG"
                source = "Understat"
                used_understat = True
            else:
                metric = player.expected_goals
                label = "FPL expected_goals"
                source = "FPL"
                used_fpl = True
            mid_fwd_rows.append(
                (
                    metric,
                    RankingRow(
                        rank=0,
                        element_id=player.id,
                        player=player.web_name,
                        club=club.short_name,
                        position=player.element_type.short_name,
                        metric=round(metric, 2),
                        metric_label=label,
                        secondary=None,
                        secondary_label=None,
                        clean_sheets=None,
                        total_points=player.total_points,
                        source=source,
                    ),
                )
            )
        elif player.element_type is Position.DEF:
            if us_row is not None:
                xa = us_row.xa
                xa_label = "Understat xA"
                source = "Understat + FPL CS"
                used_understat = True
            else:
                xa = player.expected_assists
                xa_label = "FPL expected_assists"
                source = "FPL"
                used_fpl = True
            cs = player.clean_sheets
            metric = xa + float(cs)
            def_rows.append(
                (
                    metric,
                    RankingRow(
                        rank=0,
                        element_id=player.id,
                        player=player.web_name,
                        club=club.short_name,
                        position="DEF",
                        metric=round(metric, 2),
                        metric_label=f"{xa_label} + clean sheets",
                        secondary=round(xa, 2),
                        secondary_label=xa_label,
                        clean_sheets=cs,
                        total_points=player.total_points,
                        source=source,
                    ),
                )
            )
        elif player.element_type is Position.GKP:
            cs = player.clean_sheets
            gkp_rows.append(
                (
                    float(cs),
                    RankingRow(
                        rank=0,
                        element_id=player.id,
                        player=player.web_name,
                        club=club.short_name,
                        position="GKP",
                        metric=cs,
                        metric_label="Season clean sheets (FPL)",
                        secondary=None,
                        secondary_label=None,
                        clean_sheets=cs,
                        total_points=player.total_points,
                        source="FPL",
                    ),
                )
            )

    def _finalize(
        items: list[tuple[float, RankingRow]],
        *,
        position: Position,
        title: str,
        metric_help: str,
        source_note: str,
    ) -> PositionRankings:
        items.sort(key=lambda t: t[0], reverse=True)
        ranked: list[RankingRow] = []
        for i, (_, row) in enumerate(items, start=1):
            ranked.append(
                RankingRow(
                    rank=i,
                    element_id=row.element_id,
                    player=row.player,
                    club=row.club,
                    position=row.position,
                    metric=row.metric,
                    metric_label=row.metric_label,
                    secondary=row.secondary,
                    secondary_label=row.secondary_label,
                    clean_sheets=row.clean_sheets,
                    total_points=row.total_points,
                    source=row.source,
                )
            )
        return PositionRankings(
            position=position,
            title=title,
            metric_help=metric_help,
            source_note=source_note,
            rows=tuple(ranked),
        )

    if us is not None and used_understat:
        overall = us.source_note
        if used_fpl:
            overall += (
                " (matched where possible; unmatched / GKP CS use FPL fields)"
            )
        mid_note = us.source_note
        def_note = (
            f"{us.source_note}; clean sheets from FPL bootstrap"
        )
    else:
        overall = (
            "Understat unavailable — using FPL bootstrap expected_* / clean_sheets"
        )
        mid_note = "FPL bootstrap expected_goals (season)"
        def_note = "FPL expected_assists + season clean_sheets"

    return RankingsBundle(
        overall_points=build_overall_points_ranking(bootstrap, fixtures),
        mid_fwd=_finalize(
            mid_fwd_rows,
            position=Position.MID,
            title="MID / FWD — expected goals",
            metric_help="Ranked by season expected goals (Understat xG when available).",
            source_note=mid_note,
        ),
        defence=_finalize(
            def_rows,
            position=Position.DEF,
            title="DEF — expected assists + clean sheets",
            metric_help=(
                "Score = season expected assists + season clean sheets kept."
            ),
            source_note=def_note,
        ),
        goalkeepers=_finalize(
            gkp_rows,
            position=Position.GKP,
            title="GKP — season clean sheets",
            metric_help="Ranked by FPL season clean sheets kept.",
            source_note="FPL bootstrap clean_sheets",
        ),
        overall_source_note=overall,
    )


def load_rankings(*, try_understat: bool = True) -> RankingsBundle:
    from fpl_analyzer.api.fpl_api import FplApi

    with FplApi() as api:
        bootstrap = api.bootstrap_static()
        fixtures = api.fixtures()
    return build_rankings(
        bootstrap, fixtures=fixtures, try_understat=try_understat
    )
