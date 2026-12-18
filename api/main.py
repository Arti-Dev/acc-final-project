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
    return {"message": "This is an ACC basketball API for the class DS2002 at the University of Virginia.\n"
                       "Please view /docs for documentation"}


@app.get("/games")
def games_on_date(date: str):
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
        AND (LOWER(teams.torvik_team_name) = LOWER(?) OR LOWER(teams.espn_team_name) = LOWER(?))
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
    WITH latest AS (
        SELECT * FROM ratings
        WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM ratings)
    ),
    acc_games AS (
        SELECT
            t.espn_team_name AS acc_team,
            t.torvik_team_name AS acc_torvik,
            CASE WHEN t.espn_id = g.home_id THEN g.away_id ELSE g.home_id END AS opp_id,
            CASE WHEN t.espn_id = g.home_id THEN g.away ELSE g.home END AS opp_name
        FROM teams t
        JOIN games g ON t.espn_id IN (g.home_id, g.away_id)
        WHERE t.is_acc = 1
    )
    SELECT
        a.acc_team,
        me.record,
        ROUND(me.adjoe, 2) - ROUND(me.adjde, 2) AS efficiency_margin,
        ROUND(AVG(opp.barthag), 4) AS avg_opp_barthag
    FROM acc_games a
    LEFT JOIN teams ot ON ot.espn_id = a.opp_id
    LEFT JOIN team_crosswalk cw ON cw.espn_id = a.opp_id AND cw.source_name = 'torvik'
    LEFT JOIN latest opp ON opp.team = COALESCE(ot.torvik_team_name, cw.team_name, a.opp_name)
    LEFT JOIN latest me ON me.team = a.acc_torvik
    GROUP BY a.acc_team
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
    FROM player_games JOIN teams ON player_games.team = teams.espn_team_name
    WHERE teams.is_acc = 1
    GROUP BY player
    ORDER BY per_game DESC
    LIMIT ?
    """
    return request(query, (limit,))

@app.get("/teams/{team}")
def specific_team(team: str):
    summary_query = """
    SELECT t.espn_team_name, t.torvik_team_name, r.record,
           r.adjoe - r.adjde AS efficiency_margin,
           r."rank.1" AS rank,
           r.snapshot_date
    FROM teams t
    JOIN ratings r ON r.team = t.torvik_team_name
    WHERE r.snapshot_date = (SELECT MAX(snapshot_date) FROM ratings)
      AND (LOWER(t.espn_team_name) = LOWER(?)
          OR LOWER(t.torvik_team_name) = LOWER(?)
      )
    """
    summaries = request(summary_query, (team, team))
    if not summaries:
        raise HTTPException(status_code=404, detail=f"Team '{team}' not found")

    summary = summaries[0]
    games_query = """
    SELECT est_date AS date, opponent, margin
    FROM team_games
    WHERE LOWER(team) = LOWER(?) OR LOWER(torvik_team) = LOWER(?)
    ORDER BY est_date DESC, game_id DESC
    LIMIT 5
    """
    last_five_games = request(
        games_query,
        (summary["espn_team_name"], summary["torvik_team_name"]),
    )

    return {
        "team": summary["espn_team_name"],
        "record": summary["record"],
        "efficiency_margin": summary["efficiency_margin"],
        "rank": summary["rank"],
        "snapshot_date": summary["snapshot_date"],
        "last_five_games": last_five_games,
    }
