import os
import sqlite3
from typing import List, Tuple, Dict

DB_NAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "treasure_game.db")


def get_connection() -> sqlite3.Connection:
    """Opens a connection with foreign key enforcement turned on."""
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Creates all tables if they don't exist yet. Safe to call every startup."""
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS players (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS games (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                player_id INTEGER NOT NULL,
                difficulty TEXT NOT NULL CHECK (difficulty IN ('easy', 'medium', 'hard')),
                status TEXT NOT NULL DEFAULT 'in_progress'
                    CHECK (status IN ('in_progress', 'won', 'lost')),
                score INTEGER,
                moves INTEGER,
                time_taken INTEGER,
                started_at TEXT DEFAULT CURRENT_TIMESTAMP,
                ended_at TEXT,
                FOREIGN KEY (player_id) REFERENCES players (id)
            )
        """)

        # node_type covers normal / trap / note / treasure / start in one table.
        # penalty_* and reward_* are NULL unless relevant to that node's type.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS game_nodes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game_id INTEGER NOT NULL,
                label TEXT NOT NULL,
                node_type TEXT NOT NULL
                    CHECK (node_type IN ('start', 'normal', 'trap', 'note', 'treasure')),
                penalty_lives INTEGER,
                penalty_score INTEGER,
                reward_type TEXT CHECK (reward_type IN ('life', 'score') OR reward_type IS NULL),
                reward_value INTEGER,
                FOREIGN KEY (game_id) REFERENCES games (id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS game_edges (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game_id INTEGER NOT NULL,
                node_a TEXT NOT NULL,
                node_b TEXT NOT NULL,
                FOREIGN KEY (game_id) REFERENCES games (id)
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_games_score ON games (score DESC)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_nodes_game ON game_nodes (game_id)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_edges_game ON game_edges (game_id)
        """)


def get_or_create_player(name: str) -> int:
    with get_connection() as conn:
        row = conn.execute("SELECT id FROM players WHERE name = ?", (name,)).fetchone()
        if row:
            return row[0]
        cursor = conn.execute("INSERT INTO players (name) VALUES (?)", (name,))
        return cursor.lastrowid


def create_game(player_name: str, difficulty: str) -> int:
    """
    Starts a new game row (status='in_progress') and returns its id.
    Call this once, right when a level starts.
    """
    player_id = get_or_create_player(player_name)
    with get_connection() as conn:
        cursor = conn.execute("""
            INSERT INTO games (player_id, difficulty, status)
            VALUES (?, ?, 'in_progress')
        """, (player_id, difficulty))
        return cursor.lastrowid


def save_game_graph(game_id: int, graph: Dict[str, List[str]],
                     treasure: str, traps: List[str], notes: List[str],
                     start: str, trap_penalty=(1, 20), note_reward=("score", 20)) -> None:
    """
    Persists the graph structure and every node's role for one game.
    graph: adjacency dict like {"A": ["B", "C"], ...} (same shape your game already builds)
    """
    with get_connection() as conn:
        seen_edges = set()

        for label in graph:
            if label == start:
                node_type = "start"
            elif label == treasure:
                node_type = "treasure"
            elif label in traps:
                node_type = "trap"
            elif label in notes:
                node_type = "note"
            else:
                node_type = "normal"

            penalty_lives = trap_penalty[0] if node_type == "trap" else None
            penalty_score = trap_penalty[1] if node_type == "trap" else None
            reward_type = note_reward[0] if node_type == "note" else None
            reward_value = note_reward[1] if node_type == "note" else None

            conn.execute("""
                INSERT INTO game_nodes
                    (game_id, label, node_type, penalty_lives, penalty_score, reward_type, reward_value)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (game_id, label, node_type, penalty_lives, penalty_score, reward_type, reward_value))

            for neighbor in graph[label]:
                edge_key = tuple(sorted((label, neighbor)))
                if edge_key not in seen_edges:
                    seen_edges.add(edge_key)
                    conn.execute("""
                        INSERT INTO game_edges (game_id, node_a, node_b)
                        VALUES (?, ?, ?)
                    """, (game_id, edge_key[0], edge_key[1]))


def finish_game(game_id: int, score: int, moves: int, time_taken: int, result: str) -> None:
    """Call this once, when the game ends. result must be 'won' or 'lost'."""
    with get_connection() as conn:
        conn.execute("""
            UPDATE games
            SET status = ?, score = ?, moves = ?, time_taken = ?, ended_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (result, score, moves, time_taken, game_id))


def get_leaderboard(limit: int = 5) -> List[Tuple]:
    """Top finished games, highest score first."""
    with get_connection() as conn:
        cursor = conn.execute("""
            SELECT players.name, games.difficulty, games.score,
                   games.moves, games.time_taken, games.status, games.ended_at
            FROM games
            JOIN players ON games.player_id = players.id
            WHERE games.status IN ('won', 'lost')
            ORDER BY games.score DESC
            LIMIT ?
        """, (limit,))
        return cursor.fetchall()


# Manual test
if __name__ == "__main__":
    init_db()

    sample_graph = {
        "A": ["B", "C"],
        "B": ["A", "D"],
        "C": ["A", "D"],
        "D": ["B", "C"],
    }

    gid = create_game("TestPlayer", "easy")
    save_game_graph(gid, sample_graph, treasure="D", traps=["C"], notes=["B"], start="A")
    finish_game(gid, score=85, moves=3, time_taken=40, result="won")

    print("Leaderboard:")
    for row in get_leaderboard():
        print(row)

    with get_connection() as conn:
        print("\nNodes for that game:")
        for row in conn.execute("SELECT label, node_type, penalty_lives, penalty_score FROM game_nodes WHERE game_id = ?", (gid,)):
            print(row)
