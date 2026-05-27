# Candy Crush (Python)

A Candy Crush-like match-3 game built with Python and pygame, featuring smooth swap and disappear animations.

![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![pygame](https://img.shields.io/badge/pygame-2.0%2B-green)

## Features

- 8×8 grid with 6 candy colors
- Smooth **swap animation** — selected candy glows, both candies slide to new positions
- Invalid swaps animate back automatically
- **Pop + fade animation** for matched candies with particle bursts
- **Gravity** — remaining candies fall and new ones drop in from above
- **Chain reactions** — board re-checks after every fill
- Score tracking (10 pts per candy cleared)

## Requirements

- Python 3.8+
- pygame

## Installation & Running

```bash
pip install pygame
python3 candy_crush.py
```

## Controls

| Action | Input |
|--------|-------|
| Select a candy | Left click |
| Swap with adjacent candy | Left click adjacent |
| New game | R |
| Quit | Escape |
