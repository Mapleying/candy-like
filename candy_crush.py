#!/usr/bin/env python3
"""Candy-like match-3 game with swap and disappear animations.
Run: python3 candy_crush.py
Requires: pip install pygame
"""

import pygame
import random
import sys
import math
from enum import Enum, auto

# ── Layout ────────────────────────────────────────────────────────────────────
COLS, ROWS  = 8, 8
CELL        = 72
GRID_X      = 64
GRID_Y      = 120
WIDTH       = COLS * CELL + GRID_X * 2
HEIGHT      = ROWS * CELL + GRID_Y + 72
FPS         = 60
MIN_MATCH   = 3

# ── Visuals ───────────────────────────────────────────────────────────────────
PALETTE = [
    (220,  55,  55),   # red
    ( 50, 200,  70),   # green
    ( 50, 130, 225),   # blue
    (235, 200,  40),   # yellow
    (175,  65, 210),   # purple
    (240, 145,  40),   # orange
]

BG       = ( 15,  15,  35)
CELL_BG  = ( 35,  35,  65)


# ── State machine ─────────────────────────────────────────────────────────────
class State(Enum):
    IDLE     = auto()
    SWAPPING = auto()
    UNSWAP   = auto()
    CLEARING = auto()
    FALLING  = auto()


# ── Particle ──────────────────────────────────────────────────────────────────
class Particle:
    def __init__(self, x, y, color):
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(90, 260)
        self.x  = float(x)
        self.y  = float(y)
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed - 70
        self.color    = color
        self.life     = random.uniform(0.35, 0.70)
        self.max_life = self.life
        self.radius   = random.randint(3, 8)

    def update(self, dt):
        self.x  += self.vx * dt
        self.y  += self.vy * dt
        self.vy += 420 * dt   # gravity
        self.life -= dt

    def draw(self, surf):
        alpha = int(255 * self.life / self.max_life)
        r = max(1, int(self.radius * self.life / self.max_life))
        if alpha < 5:
            return
        tmp = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(tmp, (*self.color, alpha), (r + 1, r + 1), r)
        surf.blit(tmp, (int(self.x) - r - 1, int(self.y) - r - 1))


# ── Candy ─────────────────────────────────────────────────────────────────────
class Candy:
    RADIUS = CELL // 2 - 7

    def __init__(self, color, row, col):
        self.color    = color
        self.row      = row
        self.col      = col
        self.x        = float(GRID_X + col * CELL + CELL // 2)
        self.y        = float(GRID_Y + row * CELL + CELL // 2)
        self.tx       = self.x
        self.ty       = self.y
        self.alpha    = 255
        self.scale    = 1.0
        self.clearing = False

    def snap_target(self):
        """Update animation target to current grid position."""
        self.tx = float(GRID_X + self.col * CELL + CELL // 2)
        self.ty = float(GRID_Y + self.row * CELL + CELL // 2)

    def at_target(self):
        return abs(self.x - self.tx) < 0.8 and abs(self.y - self.ty) < 0.8

    def move(self, dt, speed=700.0):
        dx = self.tx - self.x
        dy = self.ty - self.y
        dist = math.hypot(dx, dy)
        if dist < 0.8:
            self.x, self.y = self.tx, self.ty
            return
        step = min(dist, speed * dt)
        self.x += dx / dist * step
        self.y += dy / dist * step

    def draw(self, surf, selected=False):
        r = int(self.RADIUS * self.scale)
        if r < 2 or self.alpha < 3:
            return
        c   = PALETTE[self.color]
        d   = r * 2 + 12
        tmp = pygame.Surface((d, d), pygame.SRCALPHA)
        cx  = cy = d // 2

        if selected:
            # White glow ring
            pygame.draw.circle(tmp, (255, 255, 255, min(255, self.alpha)),
                               (cx, cy), r + 6)

        # Body
        pygame.draw.circle(tmp, (*c, self.alpha), (cx, cy), r)

        # Subtle dark shading at bottom-right
        dark = tuple(max(0, v - 50) for v in c)
        pygame.draw.circle(tmp, (*dark, int(self.alpha * 0.35)),
                           (cx + 2, cy + r // 3), r * 2 // 3)

        # Bright highlight top-left
        hi = tuple(min(255, v + 115) for v in c)
        pygame.draw.circle(tmp, (*hi, int(self.alpha * 0.65)),
                           (cx - r // 3, cy - r // 3), r // 3 + 1)

        surf.blit(tmp, (int(self.x) - cx, int(self.y) - cy))


# ── Game ──────────────────────────────────────────────────────────────────────
class CandyGame:
    CLEAR_DUR = 0.45   # seconds for clearing animation

    def __init__(self):
        self.screen  = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Candy Crush")
        self.clock   = pygame.time.Clock()
        self.font_xl = pygame.font.SysFont("Arial", 40, bold=True)
        self.font_m  = pygame.font.SysFont("Arial", 26, bold=True)
        self.font_s  = pygame.font.SysFont("Arial", 17)
        self.reset()

    # ── Reset ─────────────────────────────────────────────────────────────────
    def reset(self):
        self.score      = 0
        self.selected   = None
        self.state      = State.IDLE
        self.swap_pair  = None
        self.clear_t    = 0.0
        self.particles  = []
        self.grid       = [[None] * COLS for _ in range(ROWS)]
        self._build_grid()

    def _build_grid(self):
        for r in range(ROWS):
            for c in range(COLS):
                pool = list(range(len(PALETTE)))
                # Avoid pre-built matches
                if c >= 2:
                    l1 = self.grid[r][c - 1].color
                    l2 = self.grid[r][c - 2].color
                    if l1 == l2:
                        pool = [x for x in pool if x != l1]
                if r >= 2:
                    u1 = self.grid[r - 1][c].color
                    u2 = self.grid[r - 2][c].color
                    if u1 == u2:
                        pool = [x for x in pool if x != u1]
                if not pool:
                    pool = list(range(len(PALETTE)))
                candy = Candy(random.choice(pool), r, c)
                candy.snap_target()
                self.grid[r][c] = candy

    # ── Input ─────────────────────────────────────────────────────────────────
    def _cell_at(self, mx, my):
        c = (mx - GRID_X) // CELL
        r = (my - GRID_Y) // CELL
        if 0 <= r < ROWS and 0 <= c < COLS:
            return (r, c)
        return None

    def handle_click(self, mx, my):
        if self.state != State.IDLE:
            return
        cell = self._cell_at(mx, my)
        if cell is None:
            self.selected = None
            return
        if self.selected is None:
            self.selected = cell
        elif self.selected == cell:
            self.selected = None
        elif (abs(self.selected[0] - cell[0]) +
              abs(self.selected[1] - cell[1])) == 1:
            self._begin_swap(self.selected, cell)
            self.selected = None
        else:
            self.selected = cell

    # ── Swap ──────────────────────────────────────────────────────────────────
    def _begin_swap(self, a, b):
        self.swap_pair = (a, b)
        self.state = State.SWAPPING
        ar, ac = a
        br, bc = b
        # Swap in grid structure
        self.grid[ar][ac], self.grid[br][bc] = (
            self.grid[br][bc], self.grid[ar][ac])
        # Update logical + visual targets for both candies
        for pos in (a, b):
            r, c = pos
            self.grid[r][c].row = r
            self.grid[r][c].col = c
            self.grid[r][c].snap_target()

    def _finish_swap(self):
        matches = self._find_matches()
        if matches:
            self._start_clearing(matches)
        else:
            # Reverse the swap
            self.state = State.UNSWAP
            a, b = self.swap_pair
            ar, ac = a
            br, bc = b
            self.grid[ar][ac], self.grid[br][bc] = (
                self.grid[br][bc], self.grid[ar][ac])
            for pos in (a, b):
                r, c = pos
                self.grid[r][c].row = r
                self.grid[r][c].col = c
                self.grid[r][c].snap_target()

    # ── Match finding ─────────────────────────────────────────────────────────
    def _find_matches(self):
        matched = set()

        # Horizontal runs
        for r in range(ROWS):
            c = 0
            while c < COLS:
                candy = self.grid[r][c]
                if not candy:
                    c += 1
                    continue
                color = candy.color
                run = 1
                while (c + run < COLS and
                       self.grid[r][c + run] and
                       self.grid[r][c + run].color == color):
                    run += 1
                if run >= MIN_MATCH:
                    for k in range(run):
                        matched.add((r, c + k))
                c += run

        # Vertical runs
        for c in range(COLS):
            r = 0
            while r < ROWS:
                candy = self.grid[r][c]
                if not candy:
                    r += 1
                    continue
                color = candy.color
                run = 1
                while (r + run < ROWS and
                       self.grid[r + run][c] and
                       self.grid[r + run][c].color == color):
                    run += 1
                if run >= MIN_MATCH:
                    for k in range(run):
                        matched.add((r + k, c))
                r += run

        return matched

    # ── Clearing animation ────────────────────────────────────────────────────
    def _start_clearing(self, matches):
        self.state   = State.CLEARING
        self.clear_t = self.CLEAR_DUR
        self.score  += len(matches) * 10
        for r, c in matches:
            candy = self.grid[r][c]
            if candy:
                candy.clearing = True
                for _ in range(10):
                    self.particles.append(
                        Particle(candy.x, candy.y, PALETTE[candy.color]))

    def _update_clearing(self, dt):
        self.clear_t -= dt
        frac = max(0.0, self.clear_t / self.CLEAR_DUR)  # 1 → 0

        for r in range(ROWS):
            for c in range(COLS):
                candy = self.grid[r][c]
                if candy and candy.clearing:
                    if frac > 0.5:
                        # First half: scale up (pop)
                        t = (frac - 0.5) * 2.0      # 1→0
                        candy.scale = 1.0 + 0.45 * (1.0 - t)
                        candy.alpha = 255
                    else:
                        # Second half: shrink + fade
                        t = frac * 2.0               # 1→0
                        candy.scale = 1.45 * t
                        candy.alpha = int(255 * t)

        if self.clear_t <= 0.0:
            for r in range(ROWS):
                for c in range(COLS):
                    if self.grid[r][c] and self.grid[r][c].clearing:
                        self.grid[r][c] = None
            self._start_falling()

    # ── Falling ───────────────────────────────────────────────────────────────
    def _start_falling(self):
        self.state = State.FALLING
        for col in range(COLS):
            remaining = [self.grid[r][col]
                         for r in range(ROWS)
                         if self.grid[r][col] is not None]
            n_new = ROWS - len(remaining)

            # Create new candies (they'll fall in from above)
            new_candies = [
                Candy(random.randint(0, len(PALETTE) - 1), 0, col)
                for _ in range(n_new)
            ]
            full = new_candies + remaining

            # Assign final grid positions and animation targets
            for r, candy in enumerate(full):
                candy.row = r
                candy.col = col
                candy.tx  = float(GRID_X + col * CELL + CELL // 2)
                candy.ty  = float(GRID_Y + r   * CELL + CELL // 2)
                candy.alpha = 255
                candy.scale = 1.0
                self.grid[r][col] = candy

            # Start new candies above the visible grid
            for i, candy in enumerate(new_candies):
                candy.x = float(GRID_X + col * CELL + CELL // 2)
                candy.y = float(GRID_Y - (n_new - i) * CELL + CELL // 2)

    # ── Update ────────────────────────────────────────────────────────────────
    def update(self, dt):
        # Particles
        self.particles = [p for p in self.particles if p.life > 0]
        for p in self.particles:
            p.update(dt)

        if self.state in (State.SWAPPING, State.UNSWAP):
            a, b = self.swap_pair
            ca = self.grid[a[0]][a[1]]
            cb = self.grid[b[0]][b[1]]
            ca.move(dt, 660.0)
            cb.move(dt, 660.0)
            if ca.at_target() and cb.at_target():
                if self.state == State.SWAPPING:
                    self._finish_swap()
                else:
                    self.state = State.IDLE

        elif self.state == State.CLEARING:
            self._update_clearing(dt)

        elif self.state == State.FALLING:
            all_done = True
            for r in range(ROWS):
                for c in range(COLS):
                    candy = self.grid[r][c]
                    if candy:
                        candy.move(dt, 920.0)
                        if not candy.at_target():
                            all_done = False
            if all_done:
                # Check for chain reactions
                matches = self._find_matches()
                if matches:
                    self._start_clearing(matches)
                else:
                    self.state = State.IDLE

    # ── Draw ──────────────────────────────────────────────────────────────────
    def draw(self):
        self.screen.fill(BG)

        # Title
        title = self.font_xl.render("Candy Crush", True, (255, 220, 80))
        self.screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 8))

        # Score
        score = self.font_m.render(f"Score: {self.score}", True, (255, 255, 255))
        self.screen.blit(score, (WIDTH // 2 - score.get_width() // 2, 60))

        # Grid cell backgrounds
        for r in range(ROWS):
            for c in range(COLS):
                rect = pygame.Rect(
                    GRID_X + c * CELL + 3,
                    GRID_Y + r * CELL + 3,
                    CELL - 6, CELL - 6)
                pygame.draw.rect(self.screen, CELL_BG, rect, border_radius=11)

        # Candies (draw clearing ones on top so particles read well)
        for clearing_pass in (False, True):
            for r in range(ROWS):
                for c in range(COLS):
                    candy = self.grid[r][c]
                    if candy and candy.clearing == clearing_pass:
                        candy.draw(
                            self.screen,
                            selected=(self.state == State.IDLE and
                                      self.selected == (r, c)))

        # Particles on top
        for p in self.particles:
            p.draw(self.screen)

        # Instructions
        hint = self.font_s.render(
            "Click a candy, then click an adjacent candy to swap   |   R = new game",
            True, (120, 120, 170))
        self.screen.blit(hint, (WIDTH // 2 - hint.get_width() // 2,
                                GRID_Y + ROWS * CELL + 18))

        pygame.display.flip()

    # ── Main loop ─────────────────────────────────────────────────────────────
    def run(self):
        while True:
            dt = self.clock.tick(FPS) / 1000.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_r:
                        self.reset()
                    elif event.key == pygame.K_ESCAPE:
                        pygame.quit()
                        sys.exit()
                if (event.type == pygame.MOUSEBUTTONDOWN and
                        event.button == 1):
                    self.handle_click(*event.pos)
            self.update(dt)
            self.draw()


if __name__ == "__main__":
    pygame.init()
    CandyGame().run()
