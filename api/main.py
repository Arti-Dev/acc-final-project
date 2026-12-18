from __future__ import annotations
import os
import sqlite3
from datetime import datetime

from fastapi import FastAPI, HTTPException

app = FastAPI()
database_path = os.path.join(os.path.dirname(__file__), 'acc.db')

def request(sql, params=()):
    with sqlite3.connect(database_path) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
@app.get("/")
def root():
    return {"message": "Hello from FastAPI"}


@app.get("/games")
def games_for_date(date: str):
    try:
        eastern_date = datetime.strptime(date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="date must be in YYYY-MM-DD format")
    # catch ones that don't have leading zeroes i.e. 2026-12-2
    if eastern_date.isoformat() != date:
        raise HTTPException(status_code=400, detail="date must be in YYYY-MM-DD format")

    query = """
    SELECT away, away_score, home, home_score
    FROM games
    WHERE est_date = ?
    ORDER BY utc_date, game_id
    """
    return request(query, (eastern_date.isoformat(),))

def get_team_rating_and_margin(team):
    query = """
    SELECT (adjoe - adjde) AS efficiency_margin,
        "rank.1" AS rank
    FROM ratings JOIN teams ON teams.torvik_team_name = ratings.team
    WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM ratings)
        AND (teams.torvik_team_name = ? OR teams.espn_team_name = ?)
    """

    return request(query, (team, team))

@app.get('/matchup')
def matchup(a: str, b: str):
    a_results = get_team_rating_and_margin(a)
    b_results = get_team_rating_and_margin(b)
    if len(a_results) == 0:
        raise HTTPException(
            status_code=400,
            detail=f"Team {a} not found",
        )
    elif len(b_results) == 0:
        raise HTTPException(
            status_code=400,
            detail=f"Team {b} not found",
        )

    favorite = 'Tie'
    if a_results[0]['rank'] < b_results[0]['rank']:
        favorite = a
    elif a_results[0]['rank'] > b_results[0]['rank']:
        favorite = b

    efficiency_gap = abs(b_results[0]['efficiency_margin'] - a_results[0]['efficiency_margin'])

    return [
        {'a_rating': a_results[0]['rank'],
         'b_rating': b_results[0]['rank'],
         'a_efficiency': a_results[0]['efficiency_margin'],
         'b_efficiency': b_results[0]['efficiency_margin']},
        {'favorite': favorite,
         'efficiency_gap': efficiency_gap}
    ]


@app.get('/teams')
def list_teams():
    query = """
    WITH latest_ratings AS (
    SELECT *
    FROM ratings
    WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM ratings)
    ),
    -- Unpivot games so each ACC team has one row per game played
    acc_schedule AS (
        SELECT
            t.espn_id AS acc_id,
            t.espn_team_name AS acc_team,
            t.torvik_team_name AS acc_torvik_name,
            g.game_id,
            g.away_id AS opp_id,
            g.away AS opp_espn_name
        FROM teams t
        JOIN games g ON t.espn_id = g.home_id
        WHERE t.is_acc = 1
    
        UNION ALL
    
        SELECT
            t.espn_id AS acc_id,
            t.espn_team_name AS acc_team,
            t.torvik_team_name AS acc_torvik_name,
            g.game_id,
            g.home_id AS opp_id,
            g.home AS opp_espn_name
        FROM teams t
        JOIN games g ON t.espn_id = g.away_id
        WHERE t.is_acc = 1
    ),
    -- Map opponent espn_id to Torvik's team name via teams or team_crosswalk
    opp_mapped AS (
        SELECT DISTINCT
            s.acc_id,
            s.acc_team,
            s.acc_torvik_name,
            s.game_id,
            COALESCE(ot.torvik_team_name, cw.team_name, s.opp_espn_name) AS opp_torvik_name
        FROM acc_schedule s
        LEFT JOIN teams ot ON s.opp_id = ot.espn_id
        LEFT JOIN team_crosswalk cw
            ON s.opp_id = cw.espn_id AND cw.source_name = 'torvik'
    ),
    -- Join opponent to latest ratings (LEFT JOIN preserves unrated/non-D1 opponents)
    opp_with_ratings AS (
        SELECT
            m.acc_team,
            m.acc_torvik_name,
            r.barthag AS opp_barthag
        FROM opp_mapped m
        LEFT JOIN latest_ratings r
            ON m.opp_torvik_name = r.team
    )
    SELECT
        o.acc_team,
        self_r.record,
        ROUND(self_r.adjoe, 2) - ROUND(self_r.adjde, 2) AS efficiency_margin,
        ROUND(AVG(o.opp_barthag), 4) AS avg_opp_barthag
    FROM opp_with_ratings o
    LEFT JOIN latest_ratings self_r
        ON o.acc_torvik_name = self_r.team
    GROUP BY
        o.acc_team
    ORDER BY avg_opp_barthag DESC;
    """
    return request(query)

ALLOWED_STATS = ["points", "rebounds", "assists", "steals", "blocks"]
@app.get("/leaders/{stat}")
def leaders(stat: str, limit: int = 10) -> list[dict]:
    column = stat.lower()
    if column not in ALLOWED_STATS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported stat '{stat}'. Allowed: {', '.join(ALLOWED_STATS)}",
        )
    query = f"""
    SELECT player, AVG({column}) AS per_game
    FROM player_games
    GROUP BY player
    ORDER BY per_game DESC
    LIMIT ?
    """
    return request(query, (limit,))
