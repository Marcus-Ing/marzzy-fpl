"""Player rankings by position — Understat preferred, FPL expected_* fallback."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fpl_analyzer.data.players import Player, Position, parse_players
from fpl_analyzer.data.teams import Team, parse_teams
from fpl_analyzer.data.understat import (
    UnderstatPayload,
    fetch_understat_epl,
    match_understat,
)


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
class RankingsBundle:
    mid_fwd: PositionRankings
    defence: PositionRankings
    goalkeepers: PositionRankings
    overall_source_note: str


def _club(teams: dict[int, Team], team_id: int) -> Team:
    return teams.get(team_id) or Team(id=team_id, name="?", short_name="?", code=0)


def build_rankings(
    bootstrap: dict[str, Any],
    *,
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
    return build_rankings(bootstrap, try_understat=try_understat)
