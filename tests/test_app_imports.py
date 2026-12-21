"""The Streamlit app must import the names it uses from rankings and helpers."""

from __future__ import annotations


def test_app_imports_rankings_and_helper_names() -> None:
    from fpl_analyzer.analysis.rankings import (
        OverallPointsRanking,
        RankingsBundle,
        build_rankings,
    )
    from fpl_analyzer.api.fpl_api import FplApi, FplApiError
    from fpl_analyzer.config import RULES
    from fpl_analyzer.data.players import Position
    from fpl_analyzer.optimizer import OptimizationResult, optimize_team

    assert OverallPointsRanking.__name__ == "OverallPointsRanking"
    assert RankingsBundle.__name__ == "RankingsBundle"
    assert callable(build_rankings)
    assert FplApi.__name__ == "FplApi"
    assert issubclass(FplApiError, Exception)
    assert RULES.squad_size == 15
    assert Position.MID.short_name == "MID"
    assert OptimizationResult.__name__ == "OptimizationResult"
    assert callable(optimize_team)
