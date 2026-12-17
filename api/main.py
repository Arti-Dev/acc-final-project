from __future__ import annotations
import os
import sqlite3

from fastapi import FastAPI, HTTPException

app = FastAPI()
database_path = os.path.join(os.path.dirname(__file__), 'acc.db')

def query(sql, params=()):
    with sqlite3.connect(database_path) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
@app.get("/")
def root():
    return {"message": "Hello from FastAPI"}

@app.get('/teams')
def list_teams():
    return query('SELECT * FROM teams')

