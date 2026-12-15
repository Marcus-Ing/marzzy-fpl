"""Rankings prefer Understat when present; otherwise honest FPL labels."""

from __future__ import annotations

from fpl_analyzer.analysis.rankings import build_rankings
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
