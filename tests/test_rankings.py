"""Rankings prefer Understat when present; otherwise honest FPL labels."""

from __future__ import annotations

from fpl_analyzer.analysis.rankings import (
    BLANK_GAMEWEEK,
    build_overall_points_ranking,
    build_rankings,
    next_upcoming_gameweeks,
)
from fpl_analyzer.data.players import Position
from fpl_analyzer.data.understat import UnderstatPayload, UnderstatPlayerStats


def _bootstrap() -> dict:
    return {
        "teams": [
            {"id": 1, "name": "Arsenal", "short_name": "ARS", "code": 3},
            {"id": 2, "name": "Chelsea", "short_name": "CHE", "code": 8},
        ],
        "elements": [
            {
                "id": 10,
                "web_name": "Saka",
                "first_name": "Bukayo",
                "second_name": "Saka",
                "team": 1,
                "element_type": 3,
                "now_cost": 100,
                "cost_change_start": 0,
                "status": "a",
                "news": "",
                "form": "5.0",
                "points_per_game": "6.0",
                "total_points": 80,
                "minutes": 900,
                "starts": 10,
                "clean_sheets": 3,
                "expected_goals": "4.5",
                "expected_assists": "3.0",
                "expected_goal_involvements": "7.5",
                "ep_this": "5",
                "ep_next": "5",
                "chance_of_playing_this_round": 100,
                "chance_of_playing_next_round": 100,
                "defensive_contribution": 5,
                "selected_by_percent": "40",
            },
            {
                "id": 20,
                "web_name": "Saliba",
                "first_name": "William",
                "second_name": "Saliba",
                "team": 1,
                "element_type": 2,
                "now_cost": 60,
                "cost_change_start": 0,
                "status": "a",
                "news": "",
                "form": "4.0",
                "points_per_game": "4.0",
                "total_points": 50,
                "minutes": 900,
                "starts": 10,
                "clean_sheets": 5,
                "expected_goals": "0.5",
                "expected_assists": "1.2",
                "expected_goal_involvements": "1.7",
                "ep_this": "4",
                "ep_next": "4",
                "chance_of_playing_this_round": 100,
                "chance_of_playing_next_round": 100,
                "defensive_contribution": 20,
                "selected_by_percent": "30",
            },
            {
                "id": 30,
                "web_name": "Raya",
                "first_name": "David",
                "second_name": "Raya",
                "team": 1,
                "element_type": 1,
                "now_cost": 55,
                "cost_change_start": 0,
                "status": "a",
                "news": "",
                "form": "4.0",
                "points_per_game": "4.0",
                "total_points": 60,
                "minutes": 900,
                "starts": 10,
                "clean_sheets": 6,
                "expected_goals": "0",
                "expected_assists": "0",
                "expected_goal_involvements": "0",
                "ep_this": "4",
                "ep_next": "4",
                "chance_of_playing_this_round": 100,
                "chance_of_playing_next_round": 100,
                "defensive_contribution": 0,
                "selected_by_percent": "25",
            },
            {
                "id": 40,
                "web_name": "Jackson",
                "first_name": "Nicolas",
                "second_name": "Jackson",
                "team": 2,
                "element_type": 4,
                "now_cost": 75,
                "cost_change_start": 0,
                "status": "a",
                "news": "",
                "form": "3.0",
                "points_per_game": "3.0",
                "total_points": 40,
                "minutes": 700,
                "starts": 8,
                "clean_sheets": 1,
                "expected_goals": "6.0",
                "expected_assists": "1.0",
                "expected_goal_involvements": "7.0",
                "ep_this": "3",
                "ep_next": "3",
                "chance_of_playing_this_round": 100,
                "chance_of_playing_next_round": 100,
                "defensive_contribution": 2,
                "selected_by_percent": "10",
            },
        ],
    }


def test_fpl_fallback_labels_when_understat_missing() -> None:
    bundle = build_rankings(_bootstrap(), try_understat=False)
    assert "Understat unavailable" in bundle.overall_source_note
    assert bundle.mid_fwd.rows[0].player == "Jackson"
    assert bundle.mid_fwd.rows[0].metric == 6.0
    assert "FPL expected_goals" in bundle.mid_fwd.rows[0].metric_label
    assert bundle.defence.rows[0].player == "Saliba"
    assert bundle.defence.rows[0].metric == round(1.2 + 5, 2)
    assert bundle.goalkeepers.rows[0].player == "Raya"
    assert bundle.goalkeepers.rows[0].metric == 6


def test_understat_xg_preferred_when_matched() -> None:
    us = UnderstatPayload(
        season=2025,
        players=(
            UnderstatPlayerStats(
                player_name="Bukayo Saka",
                team_title="Arsenal",
                xg=9.1,
                xa=4.0,
                goals=8,
                assists=3,
                minutes=900,
            ),
        ),
        source_note="Understat EPL 2025/2026 season totals",
    )
    bundle = build_rankings(
        _bootstrap(), understat=us, try_understat=False
    )
    saka = next(r for r in bundle.mid_fwd.rows if r.player == "Saka")
    assert saka.metric == 9.1
    assert saka.source == "Understat"
    assert bundle.mid_fwd.position is Position.MID


def _element(
    *,
    pid: int,
    name: str,
    team: int,
    element_type: int,
    total_points: int,
) -> dict:
    return {
        "id": pid,
        "web_name": name,
        "first_name": name,
        "second_name": name,
        "team": team,
        "element_type": element_type,
        "now_cost": 50,
        "cost_change_start": 0,
        "status": "a",
        "news": "",
        "form": "1.0",
        "points_per_game": "1.0",
        "total_points": total_points,
        "minutes": 90,
        "starts": 1,
        "clean_sheets": 0,
        "expected_goals": "0",
        "expected_assists": "0",
        "expected_goal_involvements": "0",
        "ep_this": "1",
        "ep_next": "1",
        "chance_of_playing_this_round": 100,
        "chance_of_playing_next_round": 100,
        "defensive_contribution": 0,
        "selected_by_percent": "1",
    }


def _overall_bootstrap() -> dict:
    return {
        "events": [
            {"id": 10, "finished": True, "is_current": False, "is_next": False},
            {"id": 11, "finished": False, "is_current": True, "is_next": False},
            {"id": 12, "finished": False, "is_current": False, "is_next": True},
            {"id": 13, "finished": False, "is_current": False, "is_next": False},
            {"id": 14, "finished": False, "is_current": False, "is_next": False},
            {"id": 15, "finished": False, "is_current": False, "is_next": False},
            {"id": 16, "finished": False, "is_current": False, "is_next": False},
        ],
        "teams": [
            {"id": 1, "name": "Arsenal", "short_name": "ARS", "code": 3},
            {"id": 2, "name": "Chelsea", "short_name": "CHE", "code": 8},
            {"id": 3, "name": "Liverpool", "short_name": "LIV", "code": 14},
        ],
        "elements": [
            _element(pid=1, name="Saka", team=1, element_type=3, total_points=80),
            _element(pid=2, name="Palmer", team=2, element_type=3, total_points=70),
            _element(pid=3, name="Salah", team=3, element_type=3, total_points=10),
            _element(pid=4, name="Benchfodder", team=1, element_type=2, total_points=9),
            _element(pid=5, name="Zero", team=2, element_type=4, total_points=0),
        ],
    }


def _overall_fixtures() -> list[dict]:
    """GW11 has a blank for Liverpool; GW12 is a double for Arsenal."""
    return [
        {
            "id": 1,
            "event": 11,
            "team_h": 1,
            "team_a": 2,
            "team_h_difficulty": 3,
            "team_a_difficulty": 3,
            "kickoff_time": "2026-11-01T15:00:00Z",
            "finished": False,
            "started": False,
        },
        {
            "id": 2,
            "event": 12,
            "team_h": 1,
            "team_a": 3,
            "team_h_difficulty": 3,
            "team_a_difficulty": 3,
            "kickoff_time": "2026-11-08T12:30:00Z",
            "finished": False,
            "started": False,
        },
        {
            "id": 3,
            "event": 12,
            "team_h": 2,
            "team_a": 1,
            "team_h_difficulty": 3,
            "team_a_difficulty": 3,
            "kickoff_time": "2026-11-09T16:30:00Z",
            "finished": False,
            "started": False,
        },
        {
            "id": 4,
            "event": 13,
            "team_h": 3,
            "team_a": 2,
            "team_h_difficulty": 3,
            "team_a_difficulty": 3,
            "kickoff_time": "2026-11-22T15:00:00Z",
            "finished": False,
            "started": False,
        },
        {
            "id": 5,
            "event": 14,
            "team_h": 1,
            "team_a": 2,
            "team_h_difficulty": 3,
            "team_a_difficulty": 3,
            "kickoff_time": "2026-11-29T15:00:00Z",
            "finished": False,
            "started": False,
        },
        {
            "id": 6,
            "event": 15,
            "team_h": 2,
            "team_a": 3,
            "team_h_difficulty": 3,
            "team_a_difficulty": 3,
            "kickoff_time": "2026-12-06T15:00:00Z",
            "finished": False,
            "started": False,
        },
    ]


def test_overall_points_ranks_highest_first() -> None:
    ranking = build_overall_points_ranking(
        _overall_bootstrap(), _overall_fixtures()
    )
    assert [row.player for row in ranking.rows] == ["Saka", "Palmer", "Salah"]
    assert [row.rank for row in ranking.rows] == [1, 2, 3]
    assert ranking.rows[0].total_points == 80
    assert ranking.rows[0].position == "MID"
    assert ranking.rows[0].club == "ARS"
    assert ranking.gameweeks == (11, 12, 13, 14, 15)


def test_overall_points_excludes_under_10() -> None:
    ranking = build_overall_points_ranking(
        _overall_bootstrap(), _overall_fixtures()
    )
    names = {row.player for row in ranking.rows}
    assert "Salah" in names  # exactly 10 stays
    assert "Benchfodder" not in names
    assert "Zero" not in names
    assert all(row.total_points >= 10 for row in ranking.rows)


def test_overall_points_blank_gameweek_is_xxx() -> None:
    ranking = build_overall_points_ranking(
        _overall_bootstrap(), _overall_fixtures()
    )
    salah = next(row for row in ranking.rows if row.player == "Salah")
    # Liverpool has no GW11 fixture in the sample.
    assert salah.opponents[0] == BLANK_GAMEWEEK
    assert ranking.gameweeks[0] == 11
    saka = next(row for row in ranking.rows if row.player == "Saka")
    assert saka.opponents[0] == "CHE (H)"


def test_overall_points_double_gameweek_lists_both_opponents() -> None:
    ranking = build_overall_points_ranking(
        _overall_bootstrap(), _overall_fixtures()
    )
    saka = next(row for row in ranking.rows if row.player == "Saka")
    assert saka.opponents[1] == "LIV (H) / CHE (A)"


def test_next_upcoming_gameweeks_skips_finished() -> None:
    assert next_upcoming_gameweeks(_overall_bootstrap()) == (11, 12, 13, 14, 15)


def test_build_rankings_includes_overall_and_keeps_position_tabs() -> None:
    bundle = build_rankings(
        _overall_bootstrap(),
        fixtures=_overall_fixtures(),
        try_understat=False,
    )
    assert bundle.overall_points.rows[0].player == "Saka"
    assert bundle.mid_fwd.rows
    assert bundle.defence.rows
    assert {row.player for row in bundle.defence.rows} == {"Benchfodder"}
