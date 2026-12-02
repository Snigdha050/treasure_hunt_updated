# treasure_hunt_updated
# Treasure Hunt — A Graph Adventure

An interactive graph-traversal puzzle game built in Python with a custom Tkinter pirate-map GUI, Breadth-First Search (BFS) shortest-path proximity hints, and SQLite persistence for game states and leaderboards[cite: 11, 12, 13].

## Features

- **Random Connected Graph Generation:** Dynamically builds connected undirected isle graphs scaled by difficulty (`Easy`: 5 nodes, `Medium`: 10 nodes, `Hard`: 15 nodes)[cite: 12, 13].
- **BFS Proximity Hints:** Computes shortest-path distance from the player's current node to the hidden treasure using Breadth-First Search to provide difficulty-adjusted temperature hints[cite: 12, 13].
- **Interactive Gameplay & Events:**
  - **Cursed Isles (Traps):** Deduct `1` life and `20` score[cite: 12].
  - **Hidden Scrolls (Notes):** Grant `+1` life or `+20` score[cite: 12].
  - **Live Dashboard:** Tracks player name, difficulty, score, remaining lives, move count, elapsed timer, visited nodes, and full path history[cite: 12].
- **SQLite Persistence & Leaderboard:** Stores players, generated graph topologies (`game_nodes` and `game_edges`), and match outcomes (`won`/`lost`) in `treasure_game.db`, powering a Top 10 Leaderboard.

## Project Structure

```text
├── treasure_hunt_game.py   # Custom Tkinter pirate-map GUI, game loop, and dashboard
├── game_logic.py           # Connected graph generator and BFS shortest-path hint engine
├── game_backend.py         # SQLite schema initialization, graph persistence, and leaderboard queries
└── .gitignore              # Excludes local SQLite database files and Python bytecode
```[cite: 8, 11, 12, 13]

## Getting Started

### Prerequisites
- Python 3.8+ (uses standard library modules only: `tkinter`, `sqlite3`, `collections`, `random`, `math`, `time`, `os`)[cite: 11, 12, 13]

### Run Locally
```bash
git clone [https://github.com/Snigdha050/](https://github.com/Snigdha050/)<your-repo-name>.git
cd <your-repo-name>
python treasure_hunt_game.py
