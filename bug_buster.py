"""
BUG BUSTER // DEBUG PROTOCOL  -  Python / Pygame edition
=========================================================
Purge red cyber-bugs across 9 server bays in 30 seconds.
Protect the blue system files!

Run:   pip install pygame
       python bug_buster.py

Controls
  Mouse / touch ... click a bay
  1-9 ............. hit the bay with that number (bonus keyboard control)
  P or ESC ........ pause / resume
  M ............... toggle sound
  ENTER / SPACE ... start / restart
"""
import math
import os
import random
import sys
from array import array

import pygame

# --------------------------------------------------------------------------
# CONFIG
# --------------------------------------------------------------------------
W, H = 540, 860                       # logical resolution (window is resizable)
FPS = 60
GAME_TIME = 30.0
MAX_INTEGRITY = 3
BUG_POINTS = 100
MAX_MULTIPLIER = 4
FILE_PENALTY = 50
HS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "highscore.txt")

BUG_TAG = "BUG_ERR"
FILE_TAG = "SYS_32"

# Colours
BG = (5, 9, 16)
PANEL = (10, 18, 32)
NODE = (13, 22, 40)
BORDER = (22, 90, 110)
CYAN = (0, 240, 255)
CYAN_DIM = (14, 70, 85)
TEXT_DIM = (110, 130, 155)
WHITE = (240, 248, 255)
RED = (255, 0, 60)
RED_SOFT = (255, 95, 120)
RED_DARK = (70, 10, 25)
BLUE = (0, 136, 255)
AMBER = (255, 190, 11)
GREEN = (57, 255, 20)

# States
MENU, PLAYING, PAUSED, OVER = "menu", "playing", "paused", "over"

# --------------------------------------------------------------------------
# HELPERS
# --------------------------------------------------------------------------
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
FONT_FILES = {
    "black": "Orbitron-Black.ttf",        # big titles
    "bold": "Orbitron-ExtraBold.ttf",     # HUD numbers, buttons
    "mono": "ShareTechMono-Regular.ttf",  # small terminal text
}


def load_font(kind, size):
    """Load Orbitron / Share Tech Mono from ./fonts (falls back to a system font)."""
    path = os.path.join(FONT_DIR, FONT_FILES[kind])
    if os.path.exists(path):
        return pygame.font.Font(path, size)
    sysf = pygame.font.match_font("consolas,couriernew,dejavusansmono,monospace", bold=(kind != "mono"))
    return pygame.font.Font(sysf, size) if sysf else pygame.font.Font(None, size + 6)


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_col(c1, c2, t):
    return tuple(int(lerp(c1[i], c2[i], t)) for i in range(3))


_glow_cache = {}
_radial_cache = {}


def radial_glow(color, radius, peak):
    """Soft round glow (alpha rises toward the centre), cached."""
    key = (color, radius, peak)
    if key not in _radial_cache:
        sf = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        for i in range(radius, 0, -2):
            a = peak * (1 - i / radius) ** 1.6
            pygame.draw.circle(sf, (*color, int(a)), (radius, radius), i)
        _radial_cache[key] = sf
    return _radial_cache[key]


def draw_text(surf, text, font, color, pos, anchor="topleft", spacing=0, glow=None):
    """Render text with optional letter spacing."""
    if spacing == 0:
        img = font.render(text, True, color)
    else:
        glyphs = [font.render(ch, True, color) for ch in text]
        width = sum(g.get_width() for g in glyphs) + spacing * (len(glyphs) - 1)
        img = pygame.Surface((max(width, 1), font.get_height()), pygame.SRCALPHA)
        x = 0
        for g in glyphs:
            img.blit(g, (x, 0))
            x += g.get_width() + spacing
    r = img.get_rect()
    setattr(r, anchor, pos)
    if glow:
        key = (text, id(font), glow, spacing, color)
        g = _glow_cache.get(key)
        if g is None:
            g = pygame.mask.from_surface(img).to_surface(setcolor=(*glow, 38), unsetcolor=(0, 0, 0, 0))
            _glow_cache[key] = g
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (-1, 1), (1, -1)):
            surf.blit(g, r.move(dx, dy))
    surf.blit(img, r)
    return r


_grad_cache = {}


def gradient_text(surf, text, font, colors, center, spacing=3):
    """Horizontal multi-stop gradient text (like the BUG BUSTER title)."""
    key = (text, id(font), tuple(colors), spacing)
    if key not in _grad_cache:
        mask = pygame.Surface((1, 1), pygame.SRCALPHA)
        glyphs = [font.render(ch, True, (255, 255, 255)) for ch in text]
        width = sum(g.get_width() for g in glyphs) + spacing * (len(glyphs) - 1)
        mask = pygame.Surface((width, font.get_height()), pygame.SRCALPHA)
        x = 0
        for g in glyphs:
            mask.blit(g, (x, 0))
            x += g.get_width() + spacing
        grad = pygame.Surface(mask.get_size(), pygame.SRCALPHA)
        n = len(colors) - 1
        for px in range(width):
            t = px / max(width - 1, 1) * n
            i = min(int(t), n - 1)
            c = lerp_col(colors[i], colors[i + 1], t - i)
            pygame.draw.line(grad, c, (px, 0), (px, mask.get_height()))
        mask.blit(grad, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        _grad_cache[key] = mask
    img = _grad_cache[key]
    surf.blit(img, img.get_rect(center=center))


def rrect(surf, color, rect, radius=12, width=0, alpha=255):
    """Rounded rect with optional alpha."""
    rect = pygame.Rect(rect)
    if alpha >= 255:
        pygame.draw.rect(surf, color, rect, width, border_radius=radius)
    else:
        tmp = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(tmp, (*color, alpha), tmp.get_rect(), width, border_radius=radius)
        surf.blit(tmp, rect)


def glow_rect(surf, color, rect, radius=12, width=2, glow=8, strength=60):
    """Neon outline with soft outer glow."""
    rect = pygame.Rect(rect)
    pad = glow + 2
    tmp = pygame.Surface((rect.w + pad * 2, rect.h + pad * 2), pygame.SRCALPHA)
    for i in range(glow, 0, -2):
        a = int(strength * (1 - i / (glow + 1)))
        pygame.draw.rect(tmp, (*color, a),
                         pygame.Rect(pad - i, pad - i, rect.w + i * 2, rect.h + i * 2),
                         2, border_radius=radius + i)
    surf.blit(tmp, (rect.x - pad, rect.y - pad))
    pygame.draw.rect(surf, color, rect, width, border_radius=radius)


def glow_dot(surf, color, pos, r=3):
    tmp = pygame.Surface((r * 8, r * 8), pygame.SRCALPHA)
    pygame.draw.circle(tmp, (*color, 60), (r * 4, r * 4), r * 3)
    surf.blit(tmp, (pos[0] - r * 4, pos[1] - r * 4))
    pygame.draw.circle(surf, color, pos, r)


# --------------------------------------------------------------------------
# SOUND (synthesised, no asset files needed)
# --------------------------------------------------------------------------
class Sfx:
    def __init__(self):
        self.enabled = True
        self.ok = False
        self.sounds = {}
        try:
            pygame.mixer.init(frequency=22050, size=-16, channels=1)
            self.ok = True
        except pygame.error:
            return
        self.sounds["squash"] = self._tone([(280, 760)], 0.11, "tri", 0.35)
        self.sounds["error"] = self._tone([(145, 95)], 0.28, "saw", 0.30)
        self.sounds["start"] = self._tone([(440, 440), (554, 554), (659, 659)], 0.30, "sine", 0.30)
        self.sounds["tick"] = self._tone([(880, 880)], 0.05, "sine", 0.15)
        self.sounds["over"] = self._tone([(523, 523), (440, 440), (349, 349), (262, 262)], 0.60, "tri", 0.30)
        self.sounds["click"] = self._tone([(600, 600)], 0.04, "sine", 0.18)

    @staticmethod
    def _tone(segments, dur, wave, vol, rate=22050):
        n = int(rate * dur)
        buf = array("h")
        phase = 0.0
        seg_len = max(n // len(segments), 1)
        for i in range(n):
            f0, f1 = segments[min(i // seg_len, len(segments) - 1)]
            t = (i % seg_len) / seg_len
            freq = f0 + (f1 - f0) * t
            phase += freq / rate
            p = phase % 1.0
            if wave == "sine":
                s = math.sin(2 * math.pi * p)
            elif wave == "tri":
                s = 4 * abs(p - 0.5) - 1
            else:
                s = 2 * p - 1
            env = (1 - i / n) ** 1.5
            buf.append(int(s * env * vol * 32767))
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def play(self, name):
        if self.ok and self.enabled and name in self.sounds:
            self.sounds[name].play()


# --------------------------------------------------------------------------
# UI WIDGETS
# --------------------------------------------------------------------------
class Button:
    def __init__(self, rect, label, kind="primary", font=None):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.kind = kind          # primary | ghost | small
        self.font = font

    def hit(self, pos):
        return self.rect.collidepoint(pos)

    def draw(self, surf, mouse):
        hover = self.rect.collidepoint(mouse)
        r = self.rect
        if self.kind == "primary":
            # soft neon glow (layers grow brighter toward the button)
            pad = 22
            glow = pygame.Surface((r.w + pad * 2, r.h + pad * 2), pygame.SRCALPHA)
            peak = 95 if hover else 60
            for i in range(pad, 0, -2):
                a_ = int(peak * (1 - i / pad) ** 1.7)
                pygame.draw.rect(glow, (0, 200, 255, a_),
                                 pygame.Rect(pad - i, pad - i, r.w + i * 2, r.h + i * 2),
                                 border_radius=16 + i)
            surf.blit(glow, (r.x - pad, r.y - pad))
            grad = pygame.Surface(r.size, pygame.SRCALPHA)
            for px in range(r.w):
                pygame.draw.line(grad, lerp_col((0, 140, 255), (0, 235, 255), px / r.w), (px, 0), (px, r.h))
            mask = pygame.Surface(r.size, pygame.SRCALPHA)
            pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=16)
            grad.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            surf.blit(grad, r)
            draw_text(surf, self.label, self.font, (4, 14, 30), r.center, "center", 2)
        else:
            rad = 7 if self.kind == "small" else 14
            rrect(surf, (8, 36, 46) if not hover else (14, 62, 76), r, rad)
            glow_rect(surf, CYAN, r, rad, 1, 4 if self.kind == "small" else 6, 30 if hover else 14)
            draw_text(surf, self.label, self.font, CYAN, r.center, "center", 2 if self.kind != "small" else 1)


class FloatText:
    def __init__(self, text, pos, color, font):
        self.text, self.pos, self.color, self.font = text, list(pos), color, font
        self.age = 0.0
        self.life = 0.8

    def update(self, dt):
        self.age += dt
        self.pos[1] -= 55 * dt
        return self.age < self.life

    def draw(self, surf):
        a = max(0, 1 - (self.age / self.life) ** 2)
        img = self.font.render(self.text, True, self.color)
        img.set_alpha(int(255 * a))
        surf.blit(img, img.get_rect(center=(self.pos[0], self.pos[1])))


class Particle:
    def __init__(self, pos, color):
        ang = random.uniform(0, math.tau)
        spd = random.uniform(60, 190)
        self.pos = list(pos)
        self.vel = [math.cos(ang) * spd, math.sin(ang) * spd]
        self.color = color
        self.age = 0.0
        self.life = random.uniform(0.3, 0.55)
        self.size = random.uniform(2, 4.5)

    def update(self, dt):
        self.age += dt
        self.pos[0] += self.vel[0] * dt
        self.pos[1] += self.vel[1] * dt
        self.vel[0] *= 0.93
        self.vel[1] *= 0.93
        return self.age < self.life

    def draw(self, surf):
        a = 1 - self.age / self.life
        s = max(1, int(self.size * a * 2))
        tmp = pygame.Surface((s * 2, s * 2), pygame.SRCALPHA)
        pygame.draw.circle(tmp, (*self.color, int(255 * a)), (s, s), s)
        surf.blit(tmp, (self.pos[0] - s, self.pos[1] - s))


class Bay:
    def __init__(self, index, rect):
        self.index = index
        self.rect = rect
        self.kind = None          # "bug" | "file" | None
        self.tag = ""
        self.age = 0.0
        self.stay = 0.0

    @property
    def active(self):
        return self.kind is not None

    def clear(self):
        self.kind = None

    def spawn(self, kind, tag, stay):
        self.kind, self.tag, self.stay, self.age = kind, tag, stay, 0.0


# --------------------------------------------------------------------------
# SPRITES
# --------------------------------------------------------------------------
def draw_bug(surf, cx, cy, scale=1.0, wiggle=0.0):
    """Red cyber-bug with glowing aura."""
    s = scale
    g = radial_glow((255, 20, 60), int(52 * s), 120)
    surf.blit(g, g.get_rect(center=(cx, cy)))

    def P(x, y):  # rotate around centre by wiggle
        x, y = x * s, y * s
        c, sn = math.cos(wiggle), math.sin(wiggle)
        return (cx + x * c - y * sn, cy + x * sn + y * c)

    leg = (255, 80, 110)
    for lx, ly in [(-10, -8), (-11, 2), (-10, 12)]:
        pygame.draw.line(surf, leg, P(lx, ly), P(lx * 2.3, ly - 7 if ly < 0 else (ly if ly == 2 else ly + 7)), max(2, int(2.5 * s)))
        pygame.draw.line(surf, leg, P(-lx, ly), P(-lx * 2.3, ly - 7 if ly < 0 else (ly if ly == 2 else ly + 7)), max(2, int(2.5 * s)))
    # antennae
    pygame.draw.line(surf, (255, 150, 170), P(-4, -22), P(-10, -32), max(2, int(2 * s)))
    pygame.draw.line(surf, (255, 150, 170), P(4, -22), P(10, -32), max(2, int(2 * s)))
    # body (rotated ellipse via polygon)
    body = [P(13 * math.cos(a), 6 + 17 * math.sin(a)) for a in [i * math.tau / 28 for i in range(28)]]
    pygame.draw.polygon(surf, (235, 20, 60), body)
    pygame.draw.line(surf, (120, 10, 40), P(0, -10), P(0, 23), max(1, int(2 * s)))
    # head
    head = [P(9 * math.cos(a), -16 + 8 * math.sin(a)) for a in [i * math.tau / 20 for i in range(20)]]
    pygame.draw.polygon(surf, (170, 10, 50), head)
    # spots
    for sx, sy in [(-6, 3), (6, 12), (-6, 14), (6, 1)]:
        pygame.draw.circle(surf, (255, 225, 230), P(sx, sy), max(2, int(2.6 * s)))
    # eyes
    for ex in (-4, 4):
        pygame.draw.circle(surf, (255, 240, 120), P(ex, -17), max(2, int(2.4 * s)))


def draw_file(surf, cx, cy, scale=1.0):
    """Blue document icon."""
    s = scale
    g = radial_glow((40, 150, 255), int(50 * s), 110)
    surf.blit(g, g.get_rect(center=(cx, cy)))
    w, h, fold = 34 * s, 44 * s, 11 * s
    x0, y0 = cx - w / 2, cy - h / 2
    pts = [(x0, y0), (x0 + w - fold, y0), (x0 + w, y0 + fold), (x0 + w, y0 + h), (x0, y0 + h)]
    pygame.draw.polygon(surf, (30, 140, 255), pts)
    pygame.draw.polygon(surf, (150, 210, 255), [(x0 + w - fold, y0), (x0 + w - fold, y0 + fold), (x0 + w, y0 + fold)])
    for i, lw in enumerate((20, 20, 13)):
        ly = y0 + (17 + i * 8) * s
        pygame.draw.line(surf, (225, 242, 255), (x0 + 7 * s, ly), (x0 + (7 + lw) * s, ly), max(2, int(3 * s)))


# --------------------------------------------------------------------------
# GAME
# --------------------------------------------------------------------------
class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Bug Buster // Debug Protocol")
        self.window = pygame.display.set_mode((W, H), pygame.RESIZABLE)
        self.canvas = pygame.Surface((W, H))
        pygame.mouse.set_visible(False)      # we draw our own + crosshair
        self.clock = pygame.time.Clock()
        self.sfx = Sfx()

        self.f_title = load_font("black", 41)
        self.f_big = load_font("black", 34)
        self.f_hud = load_font("bold", 21)
        self.f_btn = load_font("bold", 17)
        self.f_med = load_font("bold", 17)
        self.f_hdr = load_font("bold", 13)
        self.f_h13 = load_font("bold", 13)
        self.f_small = load_font("mono", 15)
        self.f_tiny = load_font("mono", 12)
        self.f_tag = load_font("mono", 12)
        self.f_float = load_font("bold", 15)

        # layout
        self.frame = pygame.Rect(10, 8, W - 20, H - 16)
        self.board_top = 175
        self.board_bot = 745
        cell, gap = 150, 14
        gx = (W - (cell * 3 + gap * 2)) // 2
        gy = self.board_top + 38
        self.bays = [Bay(i, pygame.Rect(gx + (i % 3) * (cell + gap), gy + (i // 3) * (cell + gap), cell, cell))
                     for i in range(9)]

        self.btn_pause = Button((W - 205, 20, 80, 30), "PAUSE", "small", self.f_small)
        self.btn_sfx = Button((W - 115, 20, 90, 30), "SFX:ON", "small", self.f_small)
        self.btn_start = Button((W // 2 - 128, 596, 256, 58), "INITIATE DEBUG", "primary", self.f_btn)
        self.btn_resume = Button((W // 2 - 175, 470, 350, 58), "RESUME PROTOCOL", "primary", self.f_btn)
        self.btn_home_p = Button((W // 2 - 175, 542, 350, 54), "BACK TO HOMEPAGE", "ghost", self.f_btn)
        self.btn_reboot = Button((W // 2 - 175, 505, 350, 58), "REBOOT PROTOCOL", "primary", self.f_btn)
        self.btn_home_o = Button((W // 2 - 175, 577, 350, 54), "BACK TO HOMEPAGE", "ghost", self.f_btn)

        self.high_score = self._load_hs()
        self.state = MENU
        self.shake = 0.0
        self.t = 0.0
        self.reset_round()
        self.log = "DEBUG: System standing by..."

    # ---------------- persistence ----------------
    def _load_hs(self):
        try:
            with open(HS_FILE) as f:
                return int(f.read().strip())
        except (OSError, ValueError):
            return 0

    def _save_hs(self):
        try:
            with open(HS_FILE, "w") as f:
                f.write(str(self.high_score))
        except OSError:
            pass

    # ---------------- round control ----------------
    def reset_round(self):
        self.score = 0
        self.time_left = GAME_TIME
        self.integrity = MAX_INTEGRITY
        self.combo = 1
        self.streak = 0
        self.max_combo = 1
        self.hs_at_start = self.high_score
        self.purged = 0
        self.files_hit = 0
        self.spawn_timer = 0.3
        self.last_tick = None
        self.new_high = False
        self.over_reason = ""
        self.floats, self.particles = [], []
        for b in self.bays:
            b.clear()

    def start(self):
        self.reset_round()
        self.state = PLAYING
        self.log = "DEBUG: Scanning server bays..."
        self.sfx.play("start")

    def pause(self):
        if self.state == PLAYING:
            self.state = PAUSED
            for b in self.bays:
                b.clear()
            self.log = "DEBUG: Protocol paused by operator."
            self.sfx.play("click")

    def resume(self):
        if self.state == PAUSED:
            self.state = PLAYING
            self.spawn_timer = 0.0
            self.log = "DEBUG: Resuming server scan..."
            self.sfx.play("click")

    def go_home(self):
        self.reset_round()
        self.state = MENU
        self.log = "DEBUG: System standing by..."
        self.sfx.play("click")

    def end_game(self, reason):
        self.state = OVER
        self.over_reason = reason
        for b in self.bays:
            b.clear()
        self.new_high = self.high_score > self.hs_at_start
        self.log = "DEBUG: " + reason
        self.sfx.play("over")

    # ---------------- derived stats ----------------
    @property
    def multiplier(self):
        return self.combo

    @property
    def level(self):
        elapsed = GAME_TIME - self.time_left
        return min(4, 1 + int(elapsed // 8))

    def rank(self):
        s = self.score
        if s >= 3000:
            return "ROOT KERNEL GOD"
        if s >= 1800:
            return "LEAD CYBER ARCHITECT"
        if s >= 900:
            return "SYSADMIN SPECIALIST"
        return "JUNIOR DEBUGGER"

    # ---------------- gameplay ----------------
    def spawn(self):
        empty = [b for b in self.bays if not b.active]
        if not empty:
            return
        bay = random.choice(empty)
        lvl = self.level
        if random.random() < 0.72:
            kind, tag = "bug", BUG_TAG
        else:
            kind, tag = "file", FILE_TAG
        stay = (max(580, 1250 - lvl * 140) + random.random() * 250) / 1000.0
        bay.spawn(kind, tag, stay)

    def hit_bay(self, bay):
        if self.state != PLAYING or not bay.active:
            return
        cx, cy = bay.rect.center
        n = bay.index + 1
        if bay.kind == "bug":
            self.streak += 1
            self.combo = min(MAX_MULTIPLIER, 1 + self.streak // 3)
            self.max_combo = max(self.max_combo, self.combo)
            pts = BUG_POINTS * self.combo
            self.score += pts
            self.purged += 1
            self.sfx.play("squash")
            self.floats.append(FloatText(f"+{pts} PTS", (cx, cy), (255, 77, 109), self.f_float))
            for _ in range(8):
                self.particles.append(Particle((cx, cy), RED))
            self.log = f"DEBUG: Red bug purged at BAY_{n:02d} (+{pts})"
            if self.score > self.high_score:
                self.high_score = self.score
                self._save_hs()
        else:
            self.streak = 0
            self.combo = 1
            self.integrity -= 1
            self.score = max(0, self.score - FILE_PENALTY)
            self.files_hit += 1
            self.shake = 0.32
            self.sfx.play("error")
            self.floats.append(FloatText(f"-{FILE_PENALTY} COLLATERAL!", (cx, cy), (56, 189, 248), self.f_float))
            for _ in range(8):
                self.particles.append(Particle((cx, cy), BLUE))
            self.log = f"ALERT: Blue SYS_32 damaged at BAY_{n:02d}!"
        bay.clear()
        if self.integrity <= 0:
            self.end_game("SYSTEM INTEGRITY DEPLETED")

    def update(self, dt):
        self.t += dt
        self.shake = max(0.0, self.shake - dt)
        self.floats = [f for f in self.floats if f.update(dt)]
        self.particles = [p for p in self.particles if p.update(dt)]
        if self.state != PLAYING:
            return
        self.time_left -= dt
        sec = math.ceil(self.time_left)
        if sec <= 5 and sec > 0 and sec != self.last_tick:
            self.sfx.play("tick")
        self.last_tick = sec
        if self.time_left <= 0:
            self.time_left = 0
            self.end_game("PROTOCOL TIME COMPLETE")
            return
        for b in self.bays:
            if b.active:
                b.age += dt
                if b.age >= b.stay:
                    b.clear()
        self.spawn_timer -= dt
        if self.spawn_timer <= 0:
            self.spawn()
            self.spawn_timer = (max(320, 760 - self.level * 95) + random.random() * 200) / 1000.0

    # ---------------- input ----------------
    def to_logical(self, pos):
        ww, wh = self.window.get_size()
        sc = min(ww / W, wh / H)
        ox, oy = (ww - W * sc) / 2, (wh - H * sc) / 2
        return ((pos[0] - ox) / sc, (pos[1] - oy) / sc)

    def toggle_sfx(self):
        self.sfx.enabled = not self.sfx.enabled
        if self.sfx.enabled:
            self.sfx.play("click")

    def click(self, pos):
        if self.btn_sfx.hit(pos):
            self.toggle_sfx()
            return
        if self.state == MENU:
            if self.btn_start.hit(pos):
                self.start()
        elif self.state == PLAYING:
            if self.btn_pause.hit(pos):
                self.pause()
                return
            for b in self.bays:
                if b.rect.collidepoint(pos):
                    self.hit_bay(b)
                    return
        elif self.state == PAUSED:
            if self.btn_pause.hit(pos) or self.btn_resume.hit(pos):
                self.resume()
            elif self.btn_home_p.hit(pos):
                self.go_home()
        elif self.state == OVER:
            if self.btn_reboot.hit(pos):
                self.start()
            elif self.btn_home_o.hit(pos):
                self.go_home()

    def handle_event(self, e):
        if e.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.click(self.to_logical(e.pos))
        elif e.type == pygame.FINGERDOWN:
            ww, wh = self.window.get_size()
            self.click(self.to_logical((e.x * ww, e.y * wh)))
        elif e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_p, pygame.K_ESCAPE):
                if self.state == PLAYING:
                    self.pause()
                elif self.state == PAUSED:
                    self.resume()
            elif e.key == pygame.K_m:
                self.toggle_sfx()
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.state in (MENU, OVER):
                    self.start()
                elif self.state == PAUSED:
                    self.resume()
            elif self.state == PLAYING and pygame.K_1 <= e.key <= pygame.K_9:
                self.hit_bay(self.bays[e.key - pygame.K_1])

    # ---------------- drawing ----------------
    def draw_background(self, s):
        s.fill(BG)
        # ambient side glows
        glow = pygame.Surface((W, H), pygame.SRCALPHA)
        pygame.draw.circle(glow, (0, 200, 220, 14), (0, H // 3), 260)
        pygame.draw.circle(glow, (255, 30, 70, 14), (W, H - 120), 260)
        s.blit(glow, (0, 0))

    def draw_header(self, s):
        f = self.frame
        rrect(s, PANEL, f, 24)
        top = pygame.Rect(f.x, f.y, f.w, 52)
        pygame.draw.rect(s, (8, 24, 36), top, border_top_left_radius=24, border_top_right_radius=24)
        pygame.draw.line(s, CYAN_DIM, (f.x, f.y + 52), (f.right - 1, f.y + 52))
        draw_text(s, "BUG BUSTER // DEBUG PROTOCOL", self.f_hdr, CYAN, (f.x + 16, f.y + 26), "midleft", 0, glow=CYAN)
        self.btn_pause.label = "RESUME" if self.state == PAUSED else "PAUSE"
        self.btn_sfx.label = "SFX:ON" if self.sfx.enabled else "SFX:OFF"
        mouse = self.to_logical(pygame.mouse.get_pos())
        if self.state in (PLAYING, PAUSED):
            self.btn_pause.draw(s, mouse)
        self.btn_sfx.draw(s, mouse)

    def draw_hud(self, s):
        f = self.frame
        y = f.y + 62
        draw_text(s, "SCORE", self.f_tiny, TEXT_DIM, (f.x + 20, y), spacing=2)
        draw_text(s, f"{self.score:04d}", self.f_hud, WHITE, (f.x + 20, y + 16), glow=CYAN)
        draw_text(s, "HIGH SCORE", self.f_tiny, TEXT_DIM, (W // 2, y), "midtop", 2)
        draw_text(s, f"{self.high_score:04d}", self.f_hud, AMBER, (W // 2, y + 16), "midtop", glow=AMBER)
        draw_text(s, "INTEGRITY", self.f_tiny, TEXT_DIM, (f.right - 20, y + 6), "topright", 2)
        for i in range(MAX_INTEGRITY):
            r = pygame.Rect(f.right - 20 - (MAX_INTEGRITY - i) * 32 + 4, y + 28, 26, 11)
            if i < self.integrity:
                glow_dot(s, CYAN, r.center, 0) if False else None
                tmp = pygame.Surface((r.w + 12, r.h + 12), pygame.SRCALPHA)
                pygame.draw.rect(tmp, (*CYAN, 55), tmp.get_rect(), border_radius=10)
                s.blit(tmp, (r.x - 6, r.y - 6))
                pygame.draw.rect(s, CYAN, r, border_radius=7)
            else:
                pygame.draw.rect(s, RED_DARK, r, border_radius=7)
                pygame.draw.rect(s, (120, 20, 40), r, 1, border_radius=7)

        # timer
        urgent = self.time_left <= 10
        col = RED if urgent else CYAN
        ty = y + 62
        draw_text(s, "TIME REMAINING", self.f_tiny, (190, 40, 70) if urgent else TEXT_DIM, (f.x + 20, ty), spacing=2)
        secs = math.ceil(self.time_left)
        draw_text(s, f"00:{secs:02d}", self.f_tiny, col, (f.right - 20, ty), "topright", 1)
        segs = 30
        filled = math.ceil(self.time_left / GAME_TIME * segs)
        bx, bw = f.x + 20, f.w - 40
        pygame.draw.rect(s, (6, 14, 22), (bx - 2, ty + 20, bw + 4, 14), border_radius=7)
        pygame.draw.rect(s, CYAN_DIM, (bx - 2, ty + 20, bw + 4, 14), 1, border_radius=7)
        sw = bw / segs
        for i in range(segs):
            r = pygame.Rect(int(bx + i * sw + 1), ty + 23, max(int(sw - 3), 2), 8)
            if i < filled:
                pygame.draw.rect(s, col, r, border_radius=2)
            else:
                pygame.draw.rect(s, (14, 32, 44), r, border_radius=2)
        pygame.draw.line(s, CYAN_DIM, (f.x, self.board_top - 4), (f.right - 1, self.board_top - 4))

    def draw_bays(self, s):
        mpos = self.to_logical(pygame.mouse.get_pos())
        held = pygame.mouse.get_pressed()[0] and self.state == PLAYING
        for b in self.bays:
            r = b.rect
            if held and r.collidepoint(mpos):
                r = r.inflate(-9, -9)          # little "press" squash like the web version
            tint = None
            if b.kind == "bug":
                tint = RED
            elif b.kind == "file":
                tint = BLUE
            rrect(s, NODE, r, 16)
            if tint:
                halo = pygame.Surface(r.size, pygame.SRCALPHA)
                rg = radial_glow(tint, 95, 85)
                halo.blit(rg, rg.get_rect(center=(r.w // 2, r.h // 2 + 4)))
                m = pygame.Surface(r.size, pygame.SRCALPHA)
                pygame.draw.rect(m, (255, 255, 255, 255), m.get_rect(), border_radius=16)
                halo.blit(m, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
                s.blit(halo, r)
                glow_rect(s, tint, r, 16, 2, 10, 70)
            else:
                pygame.draw.rect(s, BORDER, r, 2, border_radius=16)
            draw_text(s, f"BAY_{b.index + 1:02d}", self.f_tiny, (95, 120, 145), (r.x + 12, r.y + 10), spacing=1)
            glow_dot(s, tint, (r.right - 14, r.y + 16), 3) if tint else pygame.draw.circle(s, (20, 100, 115), (r.right - 14, r.y + 16), 3)

            if b.active:
                # pop-up animation with overshoot
                t = min(b.age / 0.18, 1.0)
                pop = 1 + 2.2 * (t - 1) ** 3 + 1.2 * (t - 1) ** 2 if t < 1 else 1.0
                pop = max(0.0, min(pop, 1.15))
                clip = s.get_clip()
                s.set_clip(r.inflate(-4, -4))
                cx, cy = r.centerx, r.centery - 6 + (1 - min(t * 1.5, 1)) * 60
                if b.kind == "bug":
                    draw_bug(s, cx, cy, 1.15 * pop, math.sin(self.t * 22 + b.index) * 0.12)
                    tc, bc, bg = (255, 140, 160), RED, (70, 12, 30)
                else:
                    draw_file(s, cx, cy, 1.2 * pop)
                    tc, bc, bg = (190, 225, 255), BLUE, (14, 40, 80)
                tag = self.f_tag.render(b.tag, True, tc)
                tr = tag.get_rect(center=(r.centerx, r.bottom - 22)).inflate(14, 6)
                pygame.draw.rect(s, bg, tr, border_radius=5)
                pygame.draw.rect(s, bc, tr, 1, border_radius=5)
                s.blit(tag, tag.get_rect(center=tr.center))
                s.set_clip(clip)

    def draw_footer(self, s):
        f = self.frame
        pygame.draw.line(s, CYAN_DIM, (f.x, self.board_bot), (f.right - 1, self.board_bot))
        bw, gap = (f.w - 40 - 20) // 3, 10
        stats = [("MULTIPLIER", f"x{self.multiplier}"), ("DEBUG LEVEL", f"{self.level:02d}"), ("PURGED", f"{self.purged:02d}")]
        for i, (lab, val) in enumerate(stats):
            r = pygame.Rect(f.x + 20 + i * (bw + gap), self.board_bot + 14, bw, 52)
            rrect(s, NODE, r, 12)
            pygame.draw.rect(s, BORDER, r, 1, border_radius=12)
            draw_text(s, lab, self.f_tiny, TEXT_DIM, (r.centerx, r.y + 8), "midtop", 2)
            draw_text(s, val, self.f_med, CYAN, (r.centerx, r.y + 27), "midtop", 1)
        lr = pygame.Rect(f.x + 20, self.board_bot + 74, f.w - 40, 30)
        rrect(s, (4, 10, 18), lr, 8)
        pygame.draw.rect(s, BORDER, lr, 1, border_radius=8)
        draw_text(s, self.log[:46], self.f_small, CYAN, (lr.x + 12, lr.centery), "midleft", 1)

    def overlay(self, s):
        o = pygame.Surface((self.frame.w - 2, self.board_bot - self.board_top + 4), pygame.SRCALPHA)
        o.fill((3, 8, 14, 252))
        s.blit(o, (self.frame.x + 1, self.board_top - 4))

    def pill(self, s, text, y, color):
        img = self.f_tiny.render(text, True, color)
        r = pygame.Rect(0, 0, img.get_width() + 6 * len(text) // 2 + 34, 28)
        r.center = (W // 2, y)
        rrect(s, color, r, 14, alpha=22)
        pygame.draw.rect(s, tuple(int(c * 0.55) for c in color), r, 1, border_radius=14)
        draw_text(s, text, self.f_tiny, color, r.center, "center", 2)

    def draw_menu(self, s):
        self.overlay(s)
        self.pill(s, "MOBILE ARCADE TERMINAL", 282, CYAN)
        gradient_text(s, "BUG BUSTER", self.f_title, [CYAN, (235, 250, 255), RED], (W // 2, 340), 3)
        for i, line in enumerate(["Purge red cyber-bugs across 9 server bays in", "30 seconds. Protect blue system files!"]):
            draw_text(s, line, self.f_small, TEXT_DIM, (W // 2, 388 + i * 24), "center", 0)
        mouse = self.to_logical(pygame.mouse.get_pos())
        cw, ch = 200, 122
        for i, (kind, title, sub, col) in enumerate([
            ("bug", "RED BUG", f"Squash (+{BUG_POINTS} \u00d7 Combo)", RED_SOFT),
            ("file", "BLUE FILE", "Do NOT tap (-1 Life)", (56, 189, 248)),
        ]):
            r = pygame.Rect(W // 2 - cw - 6 + i * (cw + 12), 450, cw, ch)
            rrect(s, (11, 20, 38), r, 14)
            edge = RED if kind == "bug" else BLUE
            pygame.draw.rect(s, tuple(int(c * 0.6) for c in edge), r, 1, border_radius=14)
            if kind == "bug":
                draw_bug(s, r.centerx, r.y + 38, 0.85)
            else:
                draw_file(s, r.centerx, r.y + 38, 0.9)
            draw_text(s, title, self.f_h13, col, (r.centerx, r.y + 78), "center", 0)
            draw_text(s, sub, self.f_small, TEXT_DIM, (r.centerx, r.y + 100), "center")
        self.btn_start.rect.y = 596
        self.btn_start.draw(s, mouse)

    def draw_paused(self, s):
        self.overlay(s)
        self.pill(s, "EXECUTION SUSPENDED", 335, AMBER)
        gradient_text(s, "SYSTEM PAUSED", self.f_big, [CYAN, (235, 250, 255), RED], (W // 2, 390), 3)
        draw_text(s, "Debug timer halted. Resume protocol or return", self.f_small, TEXT_DIM, (W // 2, 436), "center", 1)
        draw_text(s, "to main terminal.", self.f_small, TEXT_DIM, (W // 2, 458), "center", 1)
        mouse = self.to_logical(pygame.mouse.get_pos())
        self.btn_resume.rect.y = 490
        self.btn_home_p.rect.y = 562
        self.btn_resume.draw(s, mouse)
        self.btn_home_p.draw(s, mouse)

    def draw_over(self, s):
        self.overlay(s)
        self.pill(s, self.over_reason, 255, RED)
        gradient_text(s, "SYSTEM REPORT", self.f_big, [CYAN, (235, 250, 255), RED], (W // 2, 310), 3)
        draw_text(s, f"RANK: {self.rank()}", self.f_small, GREEN, (W // 2, 352), "center", 2)
        if self.new_high:
            draw_text(s, "* NEW HIGH SCORE *", self.f_small, AMBER, (W // 2, 376), "center", 2)
        stats = [("FINAL SCORE", str(self.score), CYAN), ("MAX COMBO", f"x{self.max_combo}", AMBER),
                 ("BUGS PURGED", str(self.purged), RED_SOFT), ("FILES HIT", str(self.files_hit), BLUE)]
        bw, bh = 168, 70
        x0, y0 = W // 2 - bw - 7, 395
        for i, (lab, val, col) in enumerate(stats):
            r = pygame.Rect(x0 + (i % 2) * (bw + 14), y0 + (i // 2) * (bh + 12), bw, bh)
            rrect(s, NODE, r, 12)
            pygame.draw.rect(s, BORDER, r, 1, border_radius=12)
            draw_text(s, lab, self.f_tiny, TEXT_DIM, (r.centerx, r.y + 12), "midtop", 2)
            draw_text(s, val, self.f_hud, col, (r.centerx, r.y + 32), "midtop", 1)
        mouse = self.to_logical(pygame.mouse.get_pos())
        self.btn_reboot.rect.y = 570
        self.btn_home_o.rect.y = 642
        self.btn_reboot.draw(s, mouse)
        self.btn_home_o.draw(s, mouse)

    def draw(self):
        c = self.canvas
        self.draw_background(c)
        self.draw_header(c)
        self.draw_hud(c)
        self.draw_bays(c)
        for p in self.particles:
            p.draw(c)
        for ft in self.floats:
            ft.draw(c)
        self.draw_footer(c)
        if self.state == MENU:
            self.draw_menu(c)
        elif self.state == PAUSED:
            self.draw_paused(c)
        elif self.state == OVER:
            self.draw_over(c)
        # frame border (red flash when a file is hit)
        flash = self.shake > 0
        glow_rect(c, RED if flash else CYAN, self.frame, 24, 2, 12, 80 if flash else 45)

        # scale canvas to window with letterboxing + screen shake
        ww, wh = self.window.get_size()
        sc = min(ww / W, wh / H)
        scaled = pygame.transform.smoothscale(c, (int(W * sc), int(H * sc)))
        self.window.fill(BG)
        ox, oy = (ww - scaled.get_width()) // 2, (wh - scaled.get_height()) // 2
        if flash:
            ox += int(math.sin(self.t * 70) * 9 * self.shake / 0.35)
        self.window.blit(scaled, (ox, oy))
        self.draw_reticle()
        pygame.display.flip()

    def draw_reticle(self):
        """White + crosshair with cyan glow (shrinks while the button is held)."""
        if not pygame.mouse.get_focused():
            return
        mx, my = pygame.mouse.get_pos()
        k = 0.75 if pygame.mouse.get_pressed()[0] else 1.0
        r = int(15 * k)
        surf = self.window
        glow = pygame.Surface((r * 4, r * 4), pygame.SRCALPHA)
        c = r * 2
        pygame.draw.circle(glow, (0, 240, 255, 150), (c, c), int(r * 0.66), 2)
        pygame.draw.line(glow, (0, 240, 255, 90), (c - r, c), (c + r, c), 6)
        pygame.draw.line(glow, (0, 240, 255, 90), (c, c - r), (c, c + r), 6)
        surf.blit(glow, (mx - c, my - c))
        pygame.draw.line(surf, (255, 255, 255), (mx - r, my), (mx + r, my), 2)
        pygame.draw.line(surf, (255, 255, 255), (mx, my - r), (mx, my + r), 2)
        pygame.draw.circle(surf, (255, 0, 60), (mx, my), 2)

    def run(self):
        while True:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            for e in pygame.event.get():
                self.handle_event(e)
            self.update(dt)
            self.draw()


if __name__ == "__main__":
    Game().run()
