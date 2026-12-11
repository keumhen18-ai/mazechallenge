import sys
import math
import random
from collections import deque
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFrame, QStackedWidget, QButtonGroup,
    QProgressBar, QGraphicsDropShadowEffect, QSizePolicy
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QRectF, QPointF
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QPixmap, QPainterPath,
    QRadialGradient, QKeyEvent, QLinearGradient
)

COUNTDOWN_SECS = 180   # 3 minutes

sys.setrecursionlimit(5000)   # recursive maze carving on the Hard grid


# ══════════════════════════════════════════════════════════════════════════════
#  Theme
# ══════════════════════════════════════════════════════════════════════════════

class T:
    BG         = "#0b1020"
    BG2        = "#0f1530"
    SURFACE    = "#141b33"
    SURFACE_HI = "#1c2545"
    BORDER     = "#27315a"
    TEXT       = "#e7eaf3"
    MUTED      = "#8b94b0"
    SUBTLE     = "#5b6584"
    ACCENT     = "#7c5cff"
    ACCENT2    = "#4f8bff"
    P1         = "#ff6b81"
    AI         = "#22d3ee"
    GOAL       = "#fbbf24"
    HINT       = "#34d399"
    WARN       = "#fb923c"
    DANGER     = "#f43f5e"


UI_FONTS   = ["Segoe UI Variable Display", "Segoe UI", "Inter", "Helvetica Neue", "Arial"]
MONO_FONTS = ["Cascadia Mono", "Consolas", "Menlo", "Courier New"]


def font(size, weight=QFont.Weight.Normal, mono=False):
    f = QFont()
    f.setFamilies(MONO_FONTS if mono else UI_FONTS)
    f.setPointSizeF(size)
    f.setWeight(weight)
    return f


def rgba(hex_color, alpha):
    c = QColor(hex_color)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {alpha})"


def qcolor(hex_color, alpha=255):
    c = QColor(hex_color)
    c.setAlpha(alpha)
    return c


def add_shadow(widget, blur=36, dy=10, alpha=120):
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(blur)
    eff.setOffset(0, dy)
    eff.setColor(QColor(0, 0, 0, alpha))
    widget.setGraphicsEffect(eff)


def button_style(kind="ghost", accent=T.ACCENT):
    if kind == "primary":
        return f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 {T.ACCENT}, stop:1 {T.ACCENT2});
                border: none; border-radius: 12px; color: white;
                padding: 8px 22px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #8f74ff, stop:1 #6a9dff);
            }}
            QPushButton:pressed {{ background: {T.ACCENT}; }}
            QPushButton:disabled {{
                background: {T.SURFACE_HI}; color: {T.SUBTLE};
            }}
        """
    return f"""
        QPushButton {{
            background: {T.SURFACE}; border: 1px solid {T.BORDER};
            border-radius: 12px; color: {T.TEXT}; padding: 8px 18px;
        }}
        QPushButton:hover {{ background: {T.SURFACE_HI}; border-color: {rgba(accent, 160)}; }}
        QPushButton:pressed {{ background: {T.BG2}; }}
        QPushButton:checked {{
            background: {rgba(accent, 40)}; border-color: {accent}; color: {accent};
        }}
        QPushButton:disabled {{ color: {T.SUBTLE}; border-color: {T.SURFACE_HI}; }}
    """


def make_button(text, kind="ghost", accent=T.ACCENT, height=42):
    b = QPushButton(text)
    b.setFont(font(10.5, QFont.Weight.DemiBold))
    b.setFixedHeight(height)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFocusPolicy(Qt.FocusPolicy.NoFocus)   # keep arrow keys on the maze
    b.setStyleSheet(button_style(kind, accent))
    return b


# ══════════════════════════════════════════════════════════════════════════════
#  Maze logic helpers
# ══════════════════════════════════════════════════════════════════════════════

def generate_maze(rows, cols):
    maze = [[{"N": True, "S": True, "E": True, "W": True} for _ in range(cols)]
            for _ in range(rows)]
    visited = [[False] * cols for _ in range(rows)]

    def carve(r, c):
        visited[r][c] = True
        dirs = [("N", -1, 0), ("S", 1, 0), ("E", 0, 1), ("W", 0, -1)]
        random.shuffle(dirs)
        for d, dr, dc in dirs:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and not visited[nr][nc]:
                opp = {"N": "S", "S": "N", "E": "W", "W": "E"}
                maze[r][c][d] = False
                maze[nr][nc][opp[d]] = False
                carve(nr, nc)

    carve(0, 0)
    return maze


def solve_maze(maze, rows, cols, start=(0, 0)):
    end = (rows - 1, cols - 1)
    queue = deque([(start, [start])])
    visited = {start}
    dirs = {"N": (-1, 0), "S": (1, 0), "E": (0, 1), "W": (0, -1)}
    while queue:
        (r, c), path = queue.popleft()
        if (r, c) == end:
            return path
        for d, (dr, dc) in dirs.items():
            if not maze[r][c][d]:
                nr, nc = r + dr, c + dc
                if (nr, nc) not in visited:
                    visited.add((nr, nc))
                    queue.append(((nr, nc), path + [(nr, nc)]))
    return []


# ══════════════════════════════════════════════════════════════════════════════
#  Reusable widgets
# ══════════════════════════════════════════════════════════════════════════════

class Segmented(QFrame):
    """Pill-shaped segmented control (replaces combo boxes)."""

    changed = pyqtSignal(str)

    def __init__(self, options, current, accent=T.ACCENT, text_on="#ffffff", parent=None):
        super().__init__(parent)
        self.setObjectName("seg")
        self.setStyleSheet(f"""
            QFrame#seg {{
                background: {T.BG2}; border: 1px solid {T.BORDER}; border-radius: 12px;
            }}
            QFrame#seg QPushButton {{
                background: transparent; border: none; border-radius: 9px;
                color: {T.MUTED}; padding: 4px 14px;
            }}
            QFrame#seg QPushButton:hover {{ color: {T.TEXT}; background: {T.SURFACE_HI}; }}
            QFrame#seg QPushButton:checked {{ background: {accent}; color: {text_on}; }}
        """)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons = {}
        for opt in options:
            b = QPushButton(opt)
            b.setCheckable(True)
            b.setFont(font(10, QFont.Weight.DemiBold))
            b.setMinimumHeight(32)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda _=False, o=opt: self.changed.emit(o))
            self._group.addButton(b)
            lay.addWidget(b)
            self._buttons[opt] = b
        self.setValue(current)

    def value(self):
        b = self._group.checkedButton()
        return b.text() if b else ""

    def setValue(self, v):
        if v in self._buttons:
            self._buttons[v].setChecked(True)


def caption(text):
    lbl = QLabel(text.upper())
    lbl.setFont(font(8, QFont.Weight.Bold))
    lbl.setStyleSheet(f"color: {T.SUBTLE}; letter-spacing: 1.5px;")
    return lbl


# ══════════════════════════════════════════════════════════════════════════════
#  START SCREEN
# ══════════════════════════════════════════════════════════════════════════════

class StartScreen(QWidget):
    """Splash / lobby screen shown before any game starts."""

    start_requested = pyqtSignal(str, str)   # difficulty, ai_speed

    def __init__(self, parent=None):
        super().__init__(parent)

        root = QVBoxLayout(self)
        root.setContentsMargins(40, 40, 40, 40)
        root.addStretch(2)

        column = QVBoxLayout()
        column.setSpacing(0)

        # ── tag pill ─────────────────────────────────────────────────────────
        tag = QLabel("●  HUMAN  vs  AI")
        tag.setFont(font(9, QFont.Weight.Bold))
        tag.setStyleSheet(f"""
            color: {T.ACCENT}; background: {rgba(T.ACCENT, 30)};
            border: 1px solid {rgba(T.ACCENT, 90)}; border-radius: 13px;
            padding: 5px 14px; letter-spacing: 1.5px;
        """)
        tag_row = QHBoxLayout()
        tag_row.addStretch(); tag_row.addWidget(tag); tag_row.addStretch()
        column.addLayout(tag_row)
        column.addSpacing(18)

        # ── title ────────────────────────────────────────────────────────────
        title = QLabel(f"Maze <span style='color:{T.ACCENT2}'>Challenge</span>")
        title.setTextFormat(Qt.TextFormat.RichText)
        title.setFont(font(44, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(f"color: {T.TEXT};")
        column.addWidget(title)
        column.addSpacing(8)

        sub = QLabel("Race a breadth-first-search AI to the goal. "
                     "You have three minutes.")
        sub.setFont(font(12))
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setWordWrap(True)
        sub.setStyleSheet(f"color: {T.MUTED};")
        column.addWidget(sub)
        column.addSpacing(32)

        # ── settings card ────────────────────────────────────────────────────
        card = QFrame()
        card.setObjectName("card")
        card.setStyleSheet(f"""
            QFrame#card {{
                background: {rgba(T.SURFACE, 235)}; border: 1px solid {T.BORDER};
                border-radius: 22px;
            }}
        """)
        card.setMaximumWidth(560)
        add_shadow(card, blur=60, dy=18, alpha=150)

        cl = QVBoxLayout(card)
        cl.setContentsMargins(28, 26, 28, 28)
        cl.setSpacing(0)

        players = QHBoxLayout()
        players.setSpacing(14)
        players.addWidget(self._player_tile("🎮", "Player 1", "You · WASD / arrows", T.P1), 1)
        vs = QLabel("VS")
        vs.setFont(font(13, QFont.Weight.Black))
        vs.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vs.setStyleSheet(f"color: {T.SUBTLE};")
        players.addWidget(vs)
        players.addWidget(self._player_tile("🤖", "Player 2", "AI · BFS solver", T.AI), 1)
        cl.addLayout(players)
        cl.addSpacing(24)

        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {T.BORDER};")
        cl.addWidget(line)
        cl.addSpacing(22)

        self.diff_seg = Segmented(["Easy", "Medium", "Hard"], "Medium", T.ACCENT)
        self.speed_seg = Segmented(["Slow", "Normal", "Fast"], "Normal", T.AI, T.BG)

        for cap_text, seg in (("Difficulty", self.diff_seg), ("AI speed", self.speed_seg)):
            row = QHBoxLayout()
            row.addWidget(caption(cap_text))
            row.addStretch()
            row.addWidget(seg)
            cl.addLayout(row)
            cl.addSpacing(12)

        cl.addSpacing(12)
        start_btn = make_button("Start game   →", "primary", height=52)
        start_btn.setFont(font(12.5, QFont.Weight.Bold))
        start_btn.clicked.connect(self._on_start)
        cl.addWidget(start_btn)

        card_row = QHBoxLayout()
        card_row.addStretch(); card_row.addWidget(card, 1); card_row.addStretch()
        column.addLayout(card_row)
        column.addSpacing(24)

        # ── rules hint ───────────────────────────────────────────────────────
        rules = QLabel("Move with WASD or the arrow keys  ·  The hint shows your "
                       "shortest path  ·  First to the ★ wins")
        rules.setFont(font(9.5))
        rules.setAlignment(Qt.AlignmentFlag.AlignCenter)
        rules.setWordWrap(True)
        rules.setStyleSheet(f"color: {T.SUBTLE};")
        column.addWidget(rules)

        root.addLayout(column)
        root.addStretch(3)

        # slow drifting background
        self._t = 0.0
        self._pt = QTimer(self)
        self._pt.timeout.connect(self._tick)
        self._pt.start(33)

    def _player_tile(self, icon, role, name, color):
        w = QFrame()
        w.setObjectName("tile")
        w.setStyleSheet(f"""
            QFrame#tile {{
                background: {rgba(color, 18)}; border: 1px solid {rgba(color, 70)};
                border-radius: 16px;
            }}
        """)
        lay = QHBoxLayout(w)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(12)

        ico = QLabel(icon)
        ico.setFixedSize(44, 44)
        ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ico.setFont(QFont("Segoe UI Emoji", 18))
        ico.setStyleSheet(f"background: {rgba(color, 45)}; border-radius: 22px;")

        txt = QVBoxLayout()
        txt.setSpacing(0)
        rl = QLabel(role)
        rl.setFont(font(11.5, QFont.Weight.Bold))
        rl.setStyleSheet(f"color: {color};")
        nm = QLabel(name)
        nm.setFont(font(9))
        nm.setStyleSheet(f"color: {T.MUTED};")
        txt.addWidget(rl)
        txt.addWidget(nm)

        lay.addWidget(ico)
        lay.addLayout(txt, 1)
        return w

    def _on_start(self):
        self.start_requested.emit(self.diff_seg.value(), self.speed_seg.value())

    def _tick(self):
        if self.isVisible():
            self._t += 0.033
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0, QColor(T.BG2))
        bg.setColorAt(1, QColor(T.BG))
        p.fillRect(self.rect(), bg)

        # drifting colour blobs
        p.setPen(Qt.PenStyle.NoPen)
        for base_x, base_y, rad, color, phase in [
            (0.22, 0.25, 0.55, T.ACCENT, 0.0),
            (0.80, 0.70, 0.50, T.AI,     2.0),
            (0.70, 0.15, 0.35, T.P1,     4.0),
        ]:
            cx = w * base_x + math.sin(self._t * 0.35 + phase) * w * 0.04
            cy = h * base_y + math.cos(self._t * 0.30 + phase) * h * 0.04
            r = max(w, h) * rad
            g = QRadialGradient(cx, cy, r)
            g.setColorAt(0, qcolor(color, 46))
            g.setColorAt(1, qcolor(color, 0))
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(cx, cy), r, r)

        # faint dot grid
        p.setBrush(QColor(255, 255, 255, 14))
        step = 28
        for x in range(step // 2, w, step):
            for y in range(step // 2, h, step):
                p.drawEllipse(QPointF(x, y), 1.0, 1.0)


# ══════════════════════════════════════════════════════════════════════════════
#  MAZE WIDGET
# ══════════════════════════════════════════════════════════════════════════════

class MazeWidget(QWidget):
    game_over   = pyqtSignal(int)   # 1=P1, 2=AI, 0=timeout
    tick_second = pyqtSignal(int)   # remaining seconds

    DIFFICULTIES = {"Easy": (10, 10), "Medium": (18, 18), "Hard": (28, 28)}
    AI_SPEEDS    = {"Slow": 600, "Normal": 220, "Fast": 60}
    PAD = 22

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(440, 440)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.maze = []
        self.rows = self.cols = 0
        self.p1 = (0, 0)
        self.ai = (0, 0)
        self.p1_visited: set = set()
        self.ai_visited: set = set()
        self.solution: list = []
        self.ai_step_idx  = 0
        self.show_hint    = False
        self.winner       = 0
        self.game_active  = False
        self.remaining    = COUNTDOWN_SECS
        self._ai_speed_name = "Normal"

        self._hint_path = []
        self._static = None             # cached board + walls pixmap
        self._p1_disp = [0.0, 0.0]      # smoothed draw positions (row, col)
        self._ai_disp = [0.0, 0.0]

        self._countdown_timer = QTimer(self)
        self._countdown_timer.timeout.connect(self._tick_countdown)
        self._ai_timer = QTimer(self)
        self._ai_timer.timeout.connect(self._ai_step)

        self._t = 0.0
        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._tick_anim)
        self._anim_timer.start(16)

    # ── public ────────────────────────────────────────────────────────────────

    def prepare(self, difficulty="Medium", ai_speed="Normal"):
        """Build the maze but DO NOT start timers — wait for start()."""
        self.rows, self.cols = self.DIFFICULTIES[difficulty]
        self.maze     = generate_maze(self.rows, self.cols)
        self.solution = solve_maze(self.maze, self.rows, self.cols)
        self._ai_speed_name = ai_speed

        self.p1 = (0, 0)
        self.ai = (0, 0)
        self.p1_visited  = {(0, 0)}
        self.ai_visited  = {(0, 0)}
        self.ai_step_idx = 0
        self.show_hint   = False
        self._hint_path  = []
        self.winner      = 0
        self.game_active = False
        self.remaining   = COUNTDOWN_SECS
        self._p1_disp = [0.0, 0.0]
        self._ai_disp = [0.0, 0.0]
        self._static = None

        self._ai_timer.stop()
        self._countdown_timer.stop()
        self.update()

    def start(self):
        """Called when user presses START — kick off all timers."""
        if not self.maze:
            return
        self.game_active = True
        self._ai_timer.start(self.AI_SPEEDS.get(self._ai_speed_name, 220))
        self._countdown_timer.start(1000)
        self.tick_second.emit(self.remaining)
        self.setFocus()
        self.update()

    def set_ai_speed(self, speed):
        self._ai_speed_name = speed
        if self.game_active and not self.winner:
            self._ai_timer.setInterval(self.AI_SPEEDS.get(speed, 220))

    def set_hint(self, on: bool):
        self.show_hint = on
        self._refresh_hint()
        self.update()

    def toggle_hint(self):
        self.set_hint(not self.show_hint)

    # ── countdown ─────────────────────────────────────────────────────────────

    def _tick_countdown(self):
        if not self.game_active or self.winner:
            self._countdown_timer.stop()
            return
        self.remaining -= 1
        self.tick_second.emit(self.remaining)
        if self.remaining <= 0:
            self._end_game(0)
        self.update()

    # ── AI ────────────────────────────────────────────────────────────────────

    def _ai_step(self):
        if not self.game_active or self.winner:
            return
        if self.ai_step_idx < len(self.solution) - 1:
            self.ai_step_idx += 1
            self.ai = self.solution[self.ai_step_idx]
            self.ai_visited.add(self.ai)
            if self.ai == (self.rows - 1, self.cols - 1):
                self._end_game(2)
        self.update()

    def _end_game(self, who):
        self.winner      = who
        self.game_active = False
        self._ai_timer.stop()
        self._countdown_timer.stop()
        self.game_over.emit(who)

    # ── internals ─────────────────────────────────────────────────────────────

    def _refresh_hint(self):
        if self.show_hint and self.maze:
            self._hint_path = solve_maze(self.maze, self.rows, self.cols, start=self.p1)
        else:
            self._hint_path = []

    def _tick_anim(self):
        if not self.isVisible():
            return
        self._t += 0.016
        for disp, target in ((self._p1_disp, self.p1), (self._ai_disp, self.ai)):
            for i in (0, 1):
                disp[i] += (target[i] - disp[i]) * 0.35
                if abs(target[i] - disp[i]) < 0.01:
                    disp[i] = float(target[i])
        self.update()

    def _metrics(self):
        pad = self.PAD
        cs = max(min((self.width() - 2 * pad) // self.cols,
                     (self.height() - 2 * pad) // self.rows), 4)
        ox = (self.width() - cs * self.cols) // 2
        oy = (self.height() - cs * self.rows) // 2
        return cs, ox, oy

    def _board_rect(self, cs, ox, oy, margin=10):
        return QRectF(ox - margin, oy - margin,
                      cs * self.cols + 2 * margin, cs * self.rows + 2 * margin)

    def resizeEvent(self, event):
        self._static = None
        super().resizeEvent(event)

    def _build_static(self, cs, ox, oy):
        dpr = self.devicePixelRatioF()
        pm = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)

        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        board = self._board_rect(cs, ox, oy)

        # soft drop shadow
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(14, 0, -2):
            p.setBrush(QColor(0, 0, 0, 9))
            p.drawRoundedRect(board.adjusted(-i, -i + 8, i, i + 8), 18 + i, 18 + i)

        # board surface
        g = QLinearGradient(board.topLeft(), board.bottomLeft())
        g.setColorAt(0, QColor(T.SURFACE_HI))
        g.setColorAt(1, QColor(T.SURFACE))
        p.setBrush(QBrush(g))
        p.setPen(QPen(QColor(T.BORDER), 1))
        p.drawRoundedRect(board, 18, 18)

        # dot grid at cell corners
        if cs >= 10:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 18))
            for r in range(self.rows + 1):
                for c in range(self.cols + 1):
                    p.drawEllipse(QPointF(ox + c * cs, oy + r * cs), 1.0, 1.0)

        # walls (each edge drawn once)
        path = QPainterPath()
        for r in range(self.rows):
            for c in range(self.cols):
                x, y = ox + c * cs, oy + r * cs
                cell = self.maze[r][c]
                if cell["N"]:
                    path.moveTo(x, y); path.lineTo(x + cs, y)
                if cell["W"]:
                    path.moveTo(x, y); path.lineTo(x, y + cs)
                if r == self.rows - 1 and cell["S"]:
                    path.moveTo(x, y + cs); path.lineTo(x + cs, y + cs)
                if c == self.cols - 1 and cell["E"]:
                    path.moveTo(x + cs, y); path.lineTo(x + cs, y + cs)

        wall_grad = QLinearGradient(board.topLeft(), board.bottomRight())
        wall_grad.setColorAt(0, QColor("#8b7dff"))
        wall_grad.setColorAt(1, QColor("#4fc3e8"))
        pen = QPen(QBrush(wall_grad), max(2.0, cs / 7.5))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.end()
        self._static = pm

    def _center(self, rc, cs, ox, oy):
        return QPointF(ox + rc[1] * cs + cs / 2, oy + rc[0] * cs + cs / 2)

    # ── paint ─────────────────────────────────────────────────────────────────

    def paintEvent(self, _):
        if not self.maze:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cs, ox, oy = self._metrics()

        if self._static is None:
            self._build_static(cs, ox, oy)
        p.drawPixmap(0, 0, self._static)

        # trails
        p.setPen(Qt.PenStyle.NoPen)
        inset, rad = cs * 0.16, cs * 0.18
        for cells, color in ((self.ai_visited, T.AI), (self.p1_visited, T.P1)):
            p.setBrush(qcolor(color, 60))
            for r, c in cells:
                p.drawRoundedRect(QRectF(ox + c * cs + inset, oy + r * cs + inset,
                                         cs - 2 * inset, cs - 2 * inset), rad, rad)

        # hint: marching dashed line from player to goal
        if self.show_hint and len(self._hint_path) > 1:
            hp = QPainterPath(self._center(self._hint_path[0], cs, ox, oy))
            for rc in self._hint_path[1:]:
                hp.lineTo(self._center(rc, cs, ox, oy))
            pen = QPen(qcolor(T.HINT, 210), max(2.0, cs * 0.12))
            pen.setStyle(Qt.PenStyle.DashLine)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            pen.setDashOffset(-self._t * 8)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(hp)

        # goal
        gc = self._center((self.rows - 1, self.cols - 1), cs, ox, oy)
        pulse = 0.5 + 0.5 * math.sin(self._t * 3.0)
        glow_r = cs * (0.85 + 0.25 * pulse)
        glow = QRadialGradient(gc, glow_r)
        glow.setColorAt(0, qcolor(T.GOAL, 150))
        glow.setColorAt(1, qcolor(T.GOAL, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(gc, glow_r, glow_r)
        gr = cs * 0.32
        body = QRadialGradient(gc.x() - gr * 0.3, gc.y() - gr * 0.3, gr * 1.6)
        body.setColorAt(0, QColor("#fde68a"))
        body.setColorAt(1, QColor("#f59e0b"))
        p.setBrush(QBrush(body))
        p.drawEllipse(gc, gr, gr)
        if cs >= 16:
            p.setPen(QColor("#7c2d12"))
            p.setFont(font(max(6.0, gr * 0.9), QFont.Weight.Black))
            p.drawText(QRectF(gc.x() - gr, gc.y() - gr, gr * 2, gr * 2),
                       Qt.AlignmentFlag.AlignCenter, "★")

        # players (nudge apart when sharing a cell)
        off = cs * 0.14 if self.p1 == self.ai else 0.0
        ai_c = self._center(self._ai_disp, cs, ox, oy) + QPointF(off, off)
        p1_c = self._center(self._p1_disp, cs, ox, oy) - QPointF(off, off)
        self._draw_player(p, ai_c, T.AI, cs, "AI")
        self._draw_player(p, p1_c, T.P1, cs, "P1")

        # overlays
        board = self._board_rect(cs, ox, oy)
        if not self.game_active and not self.winner and self.remaining > 0:
            self._draw_overlay(p, board, "Ready when you are",
                               "Press Start, then move with WASD or the arrow keys",
                               T.ACCENT)
        elif self.winner or (not self.game_active and self.remaining <= 0):
            m, s = divmod(COUNTDOWN_SECS - self.remaining, 60)
            if self.winner == 1:
                self._draw_overlay(p, board, "🏆  You win!",
                                   f"Reached the goal in {m}:{s:02d} · New Game for a rematch",
                                   T.P1)
            elif self.winner == 2:
                self._draw_overlay(p, board, "🤖  The AI wins",
                                   f"BFS got there in {m}:{s:02d} · New Game for a rematch",
                                   T.AI)
            else:
                self._draw_overlay(p, board, "⏰  Time's up",
                                   "Nobody reached the goal · New Game to retry",
                                   T.WARN)

    def _draw_player(self, p, c, color, cs, label=""):
        r = cs * 0.30
        glow_r = r * (2.4 + 0.3 * math.sin(self._t * 4.0))
        glow = QRadialGradient(c, glow_r)
        glow.setColorAt(0, qcolor(color, 120))
        glow.setColorAt(1, qcolor(color, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(c, glow_r, glow_r)

        body = QRadialGradient(c.x() - r * 0.35, c.y() - r * 0.35, r * 1.7)
        body.setColorAt(0, QColor(color).lighter(140))
        body.setColorAt(1, QColor(color).darker(115))
        p.setBrush(QBrush(body))
        p.setPen(QPen(QColor(255, 255, 255, 230), max(1.5, cs / 18)))
        p.drawEllipse(c, r, r)

        if cs >= 24 and label:
            p.setPen(QColor(T.BG))
            p.setFont(font(max(6.0, r * 0.62), QFont.Weight.Black))
            p.drawText(QRectF(c.x() - r, c.y() - r, r * 2, r * 2),
                       Qt.AlignmentFlag.AlignCenter, label)

    def _draw_overlay(self, p, board, title, subtitle, color):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(8, 11, 24, 175))
        p.drawRoundedRect(board, 18, 18)

        cw = min(board.width() - 40, 420)
        ch = 128
        card = QRectF(board.center().x() - cw / 2, board.center().y() - ch / 2, cw, ch)
        p.setBrush(qcolor(T.SURFACE, 245))
        p.setPen(QPen(qcolor(color, 140), 1.2))
        p.drawRoundedRect(card, 18, 18)

        # accent bar
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRectF(card.center().x() - 24, card.top() + 14, 48, 4), 2, 2)

        p.setPen(QColor(color))
        p.setFont(font(20, QFont.Weight.Bold))
        p.drawText(card.adjusted(16, 26, -16, -50), Qt.AlignmentFlag.AlignCenter, title)
        p.setPen(QColor(T.MUTED))
        p.setFont(font(10))
        p.drawText(card.adjusted(16, 76, -16, -16),
                   Qt.AlignmentFlag.AlignCenter.value | Qt.TextFlag.TextWordWrap.value,
                   subtitle)

    def keyPressEvent(self, event: QKeyEvent):
        if not self.game_active or self.winner:
            return
        r, c = self.p1
        move_map = {
            Qt.Key.Key_Up:    ("N", -1,  0), Qt.Key.Key_W: ("N", -1,  0),
            Qt.Key.Key_Down:  ("S",  1,  0), Qt.Key.Key_S: ("S",  1,  0),
            Qt.Key.Key_Left:  ("W",  0, -1), Qt.Key.Key_A: ("W",  0, -1),
            Qt.Key.Key_Right: ("E",  0,  1), Qt.Key.Key_D: ("E",  0,  1),
        }
        if event.key() not in move_map:
            return
        d, dr, dc = move_map[event.key()]
        if not self.maze[r][c][d]:
            nr, nc = r + dr, c + dc
            self.p1 = (nr, nc)
            self.p1_visited.add((nr, nc))
            self._refresh_hint()
            if (nr, nc) == (self.rows - 1, self.cols - 1):
                self._end_game(1)
        self.update()


# ══════════════════════════════════════════════════════════════════════════════
#  SCORE PANEL
# ══════════════════════════════════════════════════════════════════════════════

class ScorePanel(QFrame):
    def __init__(self, icon, name, subtitle, color, parent=None):
        super().__init__(parent)
        self.setObjectName("score")
        self.setStyleSheet(f"""
            QFrame#score {{
                background: {T.SURFACE}; border: 1px solid {T.BORDER};
                border-radius: 16px;
            }}
        """)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 18, 10)
        lay.setSpacing(12)

        avatar = QLabel(icon)
        avatar.setFixedSize(42, 42)
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar.setFont(QFont("Segoe UI Emoji", 16))
        avatar.setStyleSheet(f"background: {rgba(color, 40)}; border-radius: 21px;")
        lay.addWidget(avatar)

        txt = QVBoxLayout()
        txt.setSpacing(0)
        nm = QLabel(name)
        nm.setFont(font(11, QFont.Weight.Bold))
        nm.setStyleSheet(f"color: {T.TEXT};")
        sb = QLabel(subtitle)
        sb.setFont(font(9))
        sb.setStyleSheet(f"color: {T.MUTED};")
        txt.addWidget(nm)
        txt.addWidget(sb)
        lay.addLayout(txt, 1)

        wins = QVBoxLayout()
        wins.setSpacing(0)
        self.wins_label = QLabel("0")
        self.wins_label.setFont(font(20, QFont.Weight.Bold))
        self.wins_label.setStyleSheet(f"color: {color};")
        self.wins_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        cap = caption("wins")
        cap.setAlignment(Qt.AlignmentFlag.AlignRight)
        wins.addWidget(self.wins_label)
        wins.addWidget(cap)
        lay.addLayout(wins)
        self.wins = 0

    def add_win(self):
        self.wins += 1
        self.wins_label.setText(str(self.wins))


# ══════════════════════════════════════════════════════════════════════════════
#  COUNTDOWN LABEL
# ══════════════════════════════════════════════════════════════════════════════

class CountdownLabel(QLabel):
    def __init__(self, parent=None):
        super().__init__("03:00", parent)
        self.setFont(font(18, QFont.Weight.Bold, mono=True))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumWidth(120)
        self._urgent = False
        self._flash  = False
        self._flash_timer = QTimer(self)
        self._flash_timer.timeout.connect(self._toggle_flash)
        self._set_normal()

    def _pill(self, fg, bg, border):
        self.setStyleSheet(f"""
            color: {fg}; background: {bg}; border: 1px solid {border};
            border-radius: 14px; padding: 4px 16px;
        """)

    def set_remaining(self, secs: int):
        m, s = divmod(max(secs, 0), 60)
        self.setText(f"{m:02d}:{s:02d}")
        if secs <= 30 and not self._urgent:
            self._urgent = True
            self._flash_timer.start(500)
        elif secs > 30 and self._urgent:
            self._urgent = False
            self._flash_timer.stop()
            self._set_normal()
        elif not self._urgent:
            if secs <= 60:
                self._pill(T.WARN, rgba(T.WARN, 25), rgba(T.WARN, 90))
            else:
                self._set_normal()

    def reset(self):
        self._urgent = False; self._flash = False
        self._flash_timer.stop(); self._set_normal(); self.setText("03:00")

    def freeze(self):
        """Stop flashing once the round is over."""
        if self._urgent:
            self._flash_timer.stop()
            self._pill(T.DANGER, rgba(T.DANGER, 30), rgba(T.DANGER, 120))

    def _toggle_flash(self):
        self._flash = not self._flash
        if self._flash:
            self._pill("#ffffff", rgba(T.DANGER, 200), T.DANGER)
        else:
            self._pill(T.DANGER, rgba(T.DANGER, 30), rgba(T.DANGER, 120))

    def _set_normal(self):
        self._pill(T.TEXT, T.SURFACE, T.BORDER)


# ══════════════════════════════════════════════════════════════════════════════
#  GAME SCREEN  (the actual playing area)
# ══════════════════════════════════════════════════════════════════════════════

class GameScreen(QWidget):
    back_to_menu = pyqtSignal()   # emitted when user wants to go back

    READY_MSG = "Press Start to begin  ·  WASD / arrow keys to move  ·  3 minutes on the clock"

    def __init__(self, parent=None):
        super().__init__(parent)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 16)
        root.setSpacing(12)

        # ── header ───────────────────────────────────────────────────────────
        header = QHBoxLayout()
        header.setSpacing(14)
        menu_btn = make_button("←  Menu", height=38)
        menu_btn.clicked.connect(self.back_to_menu.emit)
        header.addWidget(menu_btn)

        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel("Maze Challenge")
        title.setFont(font(17, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {T.TEXT};")
        self.meta_label = QLabel("")
        self.meta_label.setFont(font(9))
        self.meta_label.setStyleSheet(f"color: {T.MUTED};")
        titles.addWidget(title)
        titles.addWidget(self.meta_label)
        header.addLayout(titles)
        header.addStretch()

        self.countdown = CountdownLabel()
        header.addWidget(self.countdown)
        root.addLayout(header)

        # ── time bar ─────────────────────────────────────────────────────────
        self.time_bar = QProgressBar()
        self.time_bar.setRange(0, COUNTDOWN_SECS)
        self.time_bar.setValue(COUNTDOWN_SECS)
        self.time_bar.setTextVisible(False)
        self.time_bar.setFixedHeight(6)
        root.addWidget(self.time_bar)

        # ── score panels ─────────────────────────────────────────────────────
        scores = QHBoxLayout()
        scores.setSpacing(12)
        self.p1_panel = ScorePanel("🎮", "Player 1", "You · WASD / arrows", T.P1)
        self.ai_panel = ScorePanel("🤖", "AI", "Breadth-first search", T.AI)
        scores.addWidget(self.p1_panel)
        scores.addWidget(self.ai_panel)
        root.addLayout(scores)

        # ── maze ─────────────────────────────────────────────────────────────
        self.maze_widget = MazeWidget()
        self.maze_widget.game_over.connect(self._on_game_over)
        self.maze_widget.tick_second.connect(self._on_tick)
        root.addWidget(self.maze_widget, stretch=1)

        # ── controls ─────────────────────────────────────────────────────────
        ctrl = QHBoxLayout()
        ctrl.setSpacing(10)

        self.diff_seg = Segmented(["Easy", "Medium", "Hard"], "Medium", T.ACCENT)
        self.diff_seg.setToolTip("Maze size (applies on New Game)")
        self.speed_seg = Segmented(["Slow", "Normal", "Fast"], "Normal", T.AI, T.BG)
        self.speed_seg.setToolTip("AI speed (applies immediately)")
        self.speed_seg.changed.connect(self.maze_widget.set_ai_speed)
        self.speed_seg.changed.connect(lambda _: self._update_meta())

        self.hint_btn = make_button("💡  Hint", accent=T.HINT)
        self.hint_btn.setCheckable(True)
        self.hint_btn.toggled.connect(self.maze_widget.set_hint)

        new_btn = make_button("⟳  New Game")
        new_btn.clicked.connect(self._on_new_game)

        self.start_btn = make_button("▶  Start", "primary")
        self.start_btn.setMinimumWidth(120)
        self.start_btn.clicked.connect(self._on_start_click)

        ctrl.addWidget(self.diff_seg)
        ctrl.addWidget(self.speed_seg)
        ctrl.addStretch()
        for w in (self.hint_btn, new_btn, self.start_btn):
            ctrl.addWidget(w)
        root.addLayout(ctrl)

        # ── status ───────────────────────────────────────────────────────────
        self.status_label = QLabel(self.READY_MSG)
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setFont(font(9.5))
        self._set_status(self.READY_MSG)
        root.addWidget(self.status_label)

        self._game_started = False
        self._refresh_bar(COUNTDOWN_SECS)

    # ── called by MainWindow when switching to this screen ───────────────────

    def setup(self, difficulty, ai_speed):
        self.diff_seg.setValue(difficulty)
        self.speed_seg.setValue(ai_speed)
        self._reset_round(difficulty, ai_speed)

    # ── slots ─────────────────────────────────────────────────────────────────

    def _reset_round(self, difficulty, ai_speed):
        self.countdown.reset()
        self._game_started = False
        self.start_btn.setEnabled(True)
        self.start_btn.setText("▶  Start")
        self.hint_btn.blockSignals(True)
        self.hint_btn.setChecked(False)
        self.hint_btn.blockSignals(False)
        self.maze_widget.prepare(difficulty, ai_speed)
        self._refresh_bar(COUNTDOWN_SECS)
        self._update_meta()
        self._set_status(self.READY_MSG)

    def _on_start_click(self):
        if not self._game_started:
            self._game_started = True
            self.start_btn.setEnabled(False)
            self.start_btn.setText("Playing…")
            self.maze_widget.start()
            self._set_status("Go!  First to reach the ★ wins")

    def _on_new_game(self):
        self._reset_round(self.diff_seg.value(), self.speed_seg.value())

    def _on_tick(self, remaining: int):
        self.countdown.set_remaining(remaining)
        self._refresh_bar(remaining)

    def _on_game_over(self, winner: int):
        self.start_btn.setEnabled(False)
        self.start_btn.setText("▶  Start")
        self.countdown.freeze()
        if winner == 1:
            self.p1_panel.add_win()
            self._set_status("🏆  You win!  Press New Game for a rematch.", T.P1)
        elif winner == 2:
            self.ai_panel.add_win()
            self._set_status("🤖  The AI wins.  Press New Game for a rematch.", T.AI)
        else:
            self._set_status("⏰  Time's up!  Press New Game to retry.", T.WARN)

    # ── helpers ──────────────────────────────────────────────────────────────

    def _set_status(self, text, color=None):
        self.status_label.setText(text)
        weight = "600" if color else "400"
        self.status_label.setStyleSheet(f"color: {color or T.SUBTLE}; font-weight: {weight};")

    def _update_meta(self):
        mw = self.maze_widget
        self.meta_label.setText(
            f"{self.diff_seg.value()} · {mw.rows} × {mw.cols}  ·  AI {self.speed_seg.value().lower()}")

    def _refresh_bar(self, remaining: int):
        frac = max(remaining / COUNTDOWN_SECS, 0)
        if frac > 0.5:
            a, b = T.ACCENT, T.AI
        elif frac > 0.25:
            a, b = T.GOAL, T.WARN
        else:
            a, b = T.WARN, T.DANGER
        self.time_bar.setValue(max(remaining, 0))
        self.time_bar.setStyleSheet(f"""
            QProgressBar {{ background: {T.SURFACE_HI}; border: none; border-radius: 3px; }}
            QProgressBar::chunk {{
                border-radius: 3px;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {a}, stop:1 {b});
            }}
        """)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg = QLinearGradient(0, 0, 0, self.height())
        bg.setColorAt(0, QColor(T.BG2))
        bg.setColorAt(1, QColor(T.BG))
        p.fillRect(self.rect(), bg)
        g = QRadialGradient(self.width() * 0.15, 0, self.width() * 0.7)
        g.setColorAt(0, qcolor(T.ACCENT, 34))
        g.setColorAt(1, qcolor(T.ACCENT, 0))
        p.fillRect(self.rect(), g)


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN WINDOW  (QStackedWidget — start screen ↔ game screen)
# ══════════════════════════════════════════════════════════════════════════════

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Maze Challenge — Human vs AI")
        self.setMinimumSize(820, 780)
        self.resize(960, 940)
        self.setStyleSheet(f"QMainWindow {{ background: {T.BG}; }}")

        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        self.start_screen = StartScreen()
        self.game_screen  = GameScreen()

        self.stack.addWidget(self.start_screen)   # index 0
        self.stack.addWidget(self.game_screen)    # index 1

        self.start_screen.start_requested.connect(self._launch_game)
        self.game_screen.back_to_menu.connect(self._go_menu)

        self.stack.setCurrentIndex(0)

    def _launch_game(self, difficulty, ai_speed):
        self.game_screen.setup(difficulty, ai_speed)
        self.stack.setCurrentIndex(1)

    def _go_menu(self):
        # stop everything before leaving
        mw = self.game_screen.maze_widget
        mw._ai_timer.stop()
        mw._countdown_timer.stop()
        mw.game_active = False
        self.stack.setCurrentIndex(0)


# ══════════════════════════════════════════════════════════════════════════════
#  Entry
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(font(10))
    app.setStyleSheet(f"""
        QLabel {{ background: transparent; color: {T.TEXT}; }}
        QToolTip {{
            background: {T.SURFACE_HI}; color: {T.TEXT};
            border: 1px solid {T.BORDER}; padding: 6px; border-radius: 6px;
        }}
    """)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())
