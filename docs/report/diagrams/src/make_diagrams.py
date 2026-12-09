"""Draw the three report diagrams for Tawfeer as SVG files.

Run:  python3 docs/report/diagrams/src/make_diagrams.py
It writes use-case-diagram.svg, block-diagram.svg and component-diagram.svg
next to this file. Uses the Python standard library only.

Each diagram is drawn in portrait shape for the full width of a portrait A4 page
in the report (about 6.3 in), so the text prints at 7 pt or more.
"""
import math
import os
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))

FONT = "Helvetica, Arial, sans-serif"
TEAL = "#0E5A52"     # brand colour: borders, titles
TINT = "#E7F2F0"     # light teal fill
SAND = "#FBF6EC"     # warm fill for zones / notes
INK = "#1F2A2E"      # main text
GREY = "#4F5F64"     # secondary text, labels
LINE = "#3D4B4F"     # connectors


class SVG:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.parts = []

    def add(self, s):
        self.parts.append(s)

    def save(self, name):
        head = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}" font-family="{FONT}">\n'
            "<defs>\n"
            # open arrowhead (UML dependency / include / extend)
            f'<marker id="open" viewBox="0 0 16 16" refX="15" refY="8" markerWidth="16" markerHeight="16" '
            f'markerUnits="userSpaceOnUse" orient="auto-start-reverse">'
            f'<path d="M1,1 L15,8 L1,15" fill="none" stroke="{LINE}" stroke-width="1.8"/></marker>\n'
            # filled arrowhead (data flow)
            f'<marker id="solid" viewBox="0 0 14 14" refX="13" refY="7" markerWidth="14" markerHeight="14" '
            f'markerUnits="userSpaceOnUse" orient="auto-start-reverse">'
            f'<path d="M0,0 L14,7 L0,14 Z" fill="{TEAL}"/></marker>\n'
            "</defs>\n"
            f'<rect width="{self.w}" height="{self.h}" fill="#FFFFFF"/>\n'
        )
        path = os.path.join(HERE, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(head + "\n".join(self.parts) + "\n</svg>\n")
        print("wrote", path)

    # ---------- primitives ----------
    def text(self, x, y, s, size=18, weight="normal", fill=INK, anchor="middle",
             italic=False, halo=False):
        style = ' font-style="italic"' if italic else ""
        h = (' stroke="#FFFFFF" stroke-width="7" stroke-linejoin="round" paint-order="stroke"'
             if halo else "")
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" '
                 f'fill="{fill}" text-anchor="{anchor}"{style}{h}>{escape(s)}</text>')

    def lines(self, x, y, items, size=18, gap=None, **kw):
        """Draw several lines; y is the baseline of the first one."""
        gap = gap or size * 1.35
        for i, s in enumerate(items):
            self.text(x, y + i * gap, s, size=size, **kw)

    def rect(self, x1, y1, x2, y2, fill="#FFFFFF", stroke=TEAL, sw=2, rx=10, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<rect x="{x1}" y="{y1}" width="{x2 - x1}" height="{y2 - y1}" rx="{rx}" '
                 f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def line(self, pts, dash=None, head=None, tail=None, color=LINE, sw=1.8):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        me = f' marker-end="url(#{head})"' if head else ""
        ms = f' marker-start="url(#{tail})"' if tail else ""
        p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.add(f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="{sw}"'
                 f' stroke-linejoin="round"{d}{me}{ms}/>')

    def flow(self, pts, label=None, at=0.5, dx=0, dy=-9, both=False, anchor="middle",
             size=17):
        """Data-flow arrow (teal, filled head)."""
        self.line(pts, head="solid", tail="solid" if both else None, color=TEAL, sw=2.4)
        if label:
            (x1, y1), (x2, y2) = pts[-2], pts[-1]
            lx, ly = x1 + (x2 - x1) * at + dx, y1 + (y2 - y1) * at + dy
            for i, s in enumerate(label if isinstance(label, list) else [label]):
                self.text(lx, ly + i * 21, s, size=size, fill=GREY, anchor=anchor, halo=True)

    # ---------- UML pieces ----------
    def stick(self, x, y, name):
        """Stick-figure actor; (x, y) is the middle of the body."""
        c = INK
        self.add(f'<circle cx="{x}" cy="{y - 55}" r="17" fill="#FFFFFF" stroke="{c}" stroke-width="2.2"/>')
        self.line([(x, y - 38), (x, y + 10)], color=c, sw=2.2)
        self.line([(x - 28, y - 20), (x + 28, y - 20)], color=c, sw=2.2)
        self.line([(x - 24, y + 50), (x, y + 10), (x + 24, y + 50)], color=c, sw=2.2)
        self.text(x, y + 78, name, size=20, weight="bold")

    def actor_box(self, x, y, name_lines, stereo, w=250):
        """Non-human actor drawn as a classifier box with a small actor icon."""
        h = 42 + 24 * len(name_lines)
        x1, y1 = x - w / 2, y - h / 2
        self.rect(x1, y1, x1 + w, y1 + h, fill=SAND, stroke=INK, sw=2, rx=4)
        ix, iy = x1 + w - 20, y1 + 12
        self.add(f'<circle cx="{ix}" cy="{iy + 4}" r="4.5" fill="none" stroke="{INK}" stroke-width="1.4"/>')
        self.line([(ix, iy + 8.5), (ix, iy + 18)], color=INK, sw=1.4)
        self.line([(ix - 7, iy + 12), (ix + 7, iy + 12)], color=INK, sw=1.4)
        self.line([(ix - 6, iy + 26), (ix, iy + 18), (ix + 6, iy + 26)], color=INK, sw=1.4)
        self.text(x, y1 + 25, stereo, size=16, fill=GREY)
        self.lines(x, y1 + 51, name_lines, size=19, weight="bold", gap=24)
        return (x1, y1, x1 + w, y1 + h)


def ell_edge(cx, cy, rx, ry, tx, ty):
    """Point on the ellipse border in the direction of (tx, ty)."""
    dx, dy = tx - cx, ty - cy
    t = 1 / math.sqrt((dx / rx) ** 2 + (dy / ry) ** 2)
    return cx + dx * t, cy + dy * t


def ball_edge(bx, by, fx, fy, r=12):
    """Point on an interface ball facing (fx, fy)."""
    d = math.hypot(fx - bx, fy - by)
    return bx + (fx - bx) / d * r, by + (fy - by) / d * r


# =====================================================================
# 1. Use case diagram (portrait)
# =====================================================================
def use_case():
    s = SVG(1170, 1615)
    UC = {}

    def uc(key, cx, cy, w, name, uid=None, note=None, fill=TINT):
        n = 2 if uid else 1
        h = 22 + 22 * n
        s.add(f'<ellipse cx="{cx}" cy="{cy}" rx="{w / 2}" ry="{h / 2}" fill="{fill}" '
              f'stroke="{TEAL}" stroke-width="2"/>')
        if uid:
            head = uid + (f"  ({note})" if note else "")
            s.text(cx, cy - 5, head, size=16, weight="bold", fill=TEAL)
            s.text(cx, cy + 18, name, size=19, fill=INK)
        else:
            s.text(cx, cy + 7, name, size=19, fill=INK)
        UC[key] = (cx, cy, w / 2, h / 2)

    def tip(key, side):
        cx, cy, rx, ry = UC[key]
        return (cx - rx, cy) if side == "left" else (cx + rx, cy)

    def centre(key):
        return UC[key][0], UC[key][1]

    def assoc(p_from, key):
        # meet the oval at its tip nearest the actor, so lines never cross other ovals
        side = "left" if p_from[0] < UC[key][0] else "right"
        s.line([p_from, tip(key, side)], color=INK, sw=1.7)

    def dep(a, b, label, at=0.5):
        """Dashed «include»/«extend» arrow from use case a to use case b, tip to tip."""
        ax, bx = UC[a][0], UC[b][0]
        pa = tip(a, "left" if bx < ax else "right")
        pb = tip(b, "right" if bx < ax else "left")
        s.line([pa, pb], dash="8 6", head="open")
        lx = pb[0] + (pa[0] - pb[0]) * at
        ly = pb[1] + (pa[1] - pb[1]) * at
        ang = math.degrees(math.atan2(pa[1] - pb[1], pa[0] - pb[0]))
        if ang > 90:
            ang -= 180
        elif ang < -90:
            ang += 180
        s.add(f'<g transform="rotate({ang:.1f} {lx:.1f} {ly:.1f})">')
        s.text(lx, ly - 7, label, size=16, fill=GREY, halo=True)
        s.add("</g>")

    # system boundary
    s.rect(170, 12, 945, 1600, fill="#FFFFFF", stroke=INK, sw=2.2, rx=6)
    s.text(557, 50, "Tawfeer — Smart Energy Management System", size=23, weight="bold",
           fill=TEAL)

    # top part: the homeowner's use cases
    A, WA = 385, 330
    rows = [("UC1", "Log In"), ("UC2", "View Dashboard"), ("UC3", "Monitor Live Energy"),
            ("UC4", "View Energy Forecasts"), ("UC5", "View Bill & Savings"),
            ("UC6", "View AI Decisions")]
    for i, (key, name) in enumerate(rows):
        uc(key, A, 110 + i * 78, WA, name, key)
    uc("UC8", A, 578, WA, "View Performance Comparison", "UC8")
    uc("UC7", 780, 500, 300, "View Decision Explanation", "UC7")
    dep("UC7", "UC6", "«extend»")

    s.rect(625, 95, 930, 175, fill=SAND, stroke=GREY, sw=1.4, rx=2)
    s.lines(777, 128, ["UC2 – UC8 need the homeowner", "to be logged in (UC1)."],
            size=17, fill=INK, gap=24)

    # bottom part: device, planning and scheduled use cases
    B, WB = 360, 340
    C, WC = 780, 300
    uc("VAL", B, 670, WB, "Validate & Store Readings", fill="#FFFFFF")
    uc("SAFE", B, 826, WB, "Apply Local Safety Rules", fill="#FFFFFF")
    uc("BACK", B, 904, WB, "Run Backup Model (later)", fill="#FFFFFF")
    inc10 = ["Forecast Solar Energy", "Forecast Home Usage", "Predict Battery State",
             "Forecast Grid Availability", "Optimize Energy Cost", "Manage Battery Charging",
             "Schedule Flexible Devices", "Keep Critical Devices Powered"]
    for i, name in enumerate(inc10):
        uc(f"P{i}", B, 995 + i * 58, WB, name, fill="#FFFFFF")
    uc("VER", B, 1480, WB, "Validate New Model Version", fill="#FFFFFF")

    uc("UC9", C, 670, WC, "Send Sensor Data", "UC9")
    uc("UC11", C, 748, WC, "Receive Control Commands", "UC11")
    uc("UC12", C, 826, WC, "Control Home Devices", "UC12")
    uc("UC13", C, 904, WC, "Maintain Local Operation", "UC13")
    uc("UC10", C, 1198, WC, "Generate Energy Plan", "UC10", note="every 15 min")
    uc("UC14", C, 1480, WC, "Retrain AI Models", "UC14", note="weekly")
    uc("UC15", C, 1558, WC, "Fetch Weather Forecast", "UC15", note="hourly")

    dep("UC9", "VAL", "«include»")
    dep("UC13", "SAFE", "«include»", at=0.4)
    dep("BACK", "UC13", "«extend»")
    dep("UC14", "VER", "«include»")
    # UC10's eight includes share one trunk (UML shorthand for several dependencies)
    src = tip("UC10", "left")
    trunk = (src[0] + tip("P0", "right")[0]) / 2
    for i in range(len(inc10)):
        tx, ty = tip(f"P{i}", "right")
        s.line([src, (trunk, src[1]), (trunk, ty), (tx, ty)], dash="8 6", head="open")
    s.text((src[0] + trunk) / 2 + 1, src[1] - 10, "«include»", size=15, fill=GREY, halo=True)

    # actors
    hx, hy = 85, 344
    for k in ["UC1", "UC2", "UC3", "UC4", "UC5", "UC6", "UC8"]:
        assoc((hx + 28, hy - 20), k)
    s.rect(hx - 64, hy + 58, hx + 64, hy + 86, fill="#FFFFFF", stroke="none", sw=0, rx=0)
    s.stick(hx, hy, "Homeowner")

    def left_mid(box):
        return (box[0], (box[1] + box[3]) / 2)

    esp = s.actor_box(1062, 787, ["ESP32", "Controller"], "«device»", w=200)
    for k in ["UC9", "UC11", "UC12", "UC13"]:
        assoc(left_mid(esp), k)
    sch = s.actor_box(1062, 1340, ["Scheduler"], "«timer»", w=200)
    for k in ["UC10", "UC14", "UC15"]:
        assoc(left_mid(sch), k)
    wea = s.actor_box(1062, 1552, ["Weather Service", "(Open-Meteo)"], "«external system»",
                      w=200)
    assoc(left_mid(wea), "UC15")

    s.save("use-case-diagram.svg")


# =====================================================================
# 2. Architecture (block) diagram (portrait)
# =====================================================================
def block(s, x1, y1, x2, title, body, fill="#FFFFFF", dash=None, note=None, h=None):
    n = len(body) + (1 if note else 0)
    y2 = y1 + (h or 70 + 25 * n)
    s.rect(x1, y1, x2, y2, fill=fill, stroke=TEAL, sw=2.4, rx=10, dash=dash)
    cx = (x1 + x2) / 2
    s.text(cx, y1 + 34, title, size=22, weight="bold", fill=TEAL)
    s.lines(cx, y1 + 64, body, size=18, gap=25, fill=INK)
    if note:
        s.text(cx, y1 + 64 + 25 * len(body), note, size=17, fill=GREY, italic=True)
    return (x1, y1, x2, y2)


def zone(s, x1, y1, x2, y2, name):
    s.rect(x1, y1, x2, y2, fill=SAND, stroke="#C9BFA9", sw=1.6, rx=14, dash="8 6")
    s.text(x1 + 18, y1 + 28, name, size=16, weight="bold", fill=GREY, anchor="start")


def architecture():
    s = SVG(1180, 1375)
    s.text(590, 38, "Tawfeer — System Architecture", size=26, weight="bold", fill=TEAL)

    zone(s, 40, 60, 790, 525, "HOME  ·  12 V MODEL")
    zone(s, 820, 60, 1160, 525, "TESTING  ·  ON THE LAPTOP")
    zone(s, 40, 575, 1160, 1040, "SERVER  ·  TEAM LAPTOP")
    zone(s, 40, 1095, 1160, 1310, "OUTSIDE")

    # home
    block(s, 60, 105, 400, "Sensors",
          ["INA219 ×4 — voltage & current", "BH1750 — light", "BME280 — air temp & humidity",
           "DS18B20 — battery temperature", "DS3231 — real-time clock"])
    block(s, 440, 105, 770, "Power & Devices",
          ["20 W panel + PWM controller", "12 V 7 Ah battery",
           "19 V adapter = “grid” (relay 1)", "XL4015 grid charger (relay 2)",
           "LED lamp (critical)", "fan (flexible)"])
    block(s, 220, 395, 620, "ESP32 Controller",
          ["reads sensors · drives relays", "local safety rules"], h=110)
    s.flow([(300, 300), (300, 395)], "readings", dx=12, dy=6, anchor="start")
    s.flow([(580, 395), (580, 325)], "on / off", dx=12, dy=6, anchor="start")

    # testing
    block(s, 840, 105, 1140, "Simulator",
          ["virtual ESP32 for testing", "real Damascus weather", "2022–2024"], dash="8 6")

    # server
    block(s, 100, 630, 1140, "FastAPI Backend",
          ["device gateway · control loop · bill calculator",
           "scheduler · dashboard REST API"], h=110)
    s.flow([(380, 505), (380, 630)], ["readings every 5 s", "HTTP / JSON"], dx=-12, dy=-24,
           anchor="end")
    s.flow([(520, 630), (520, 505)], ["commands + reason", "every 15 min"], dx=12, dy=-24,
           anchor="start")
    s.flow([(990, 250), (990, 630)], "same device API", both=True, at=0.45, dx=-12,
           anchor="end")

    block(s, 100, 820, 380, "AI Prediction Models",
          ["Moirai · MOMENT", "TimesFM + XGBoost", "XGBoost (grid, decision)"],
          note="retrained weekly")
    block(s, 460, 820, 740, "Energy Planner",
          ["PuLP optimizer", "24 h least-cost plan", "re-planned every 15 min"], h=170)
    block(s, 860, 820, 1140, "PostgreSQL",
          ["readings · forecasts", "plans with reasons", "model versions · bills"], h=170)
    s.flow([(240, 740), (240, 820)], "input data", dx=12, dy=6, anchor="start")
    s.flow([(380, 905), (460, 905)], "forecasts", dy=-12, size=16)
    s.flow([(600, 820), (600, 740)], "plan + reason", dx=12, dy=6, anchor="start")
    s.flow([(1000, 740), (1000, 820)], "store / read", both=True, dx=12, dy=6,
           anchor="start")

    # outside
    block(s, 60, 1145, 380, "Open-Meteo", ["weather forecast API"], h=95)
    block(s, 620, 1145, 980, "Web Dashboard", ["React + TypeScript"], h=95)
    s.flow([(75, 1145), (75, 685), (100, 685)])
    s.text(90, 1072, "hourly forecast", size=17, fill=GREY, anchor="start", halo=True)
    s.flow([(800, 1145), (800, 740)], both=True)
    s.text(812, 1072, "REST API", size=17, fill=GREY, anchor="start", halo=True)
    s.stick(1085, 1205, "Homeowner")
    s.line([(980, 1192), (1057, 1185)], color=INK, sw=1.8)

    # legend
    s.flow([(40, 1350), (105, 1350)])
    s.text(118, 1356, "data flow", size=17, fill=GREY, anchor="start")
    s.rect(265, 1336, 320, 1364, fill="#FFFFFF", stroke=TEAL, sw=2.4, rx=4, dash="8 6")
    s.text(334, 1356, "used for testing before the hardware is ready", size=17, fill=GREY,
           anchor="start")

    s.save("block-diagram.svg")


# =====================================================================
# 3. Component diagram (portrait)
# =====================================================================
def component(s, x1, y1, x2, name, tech, stereo="«component»", items=None):
    y2 = y1 + (112 + 28 * len(items) if items else 105)
    s.rect(x1, y1, x2, y2, fill=TINT if stereo == "«component»" else SAND, stroke=TEAL,
           sw=2.4, rx=4)
    # component icon
    ix, iy = x2 - 36, y1 + 12
    s.rect(ix, iy, ix + 24, iy + 28, fill="#FFFFFF", stroke=TEAL, sw=1.5, rx=1)
    s.rect(ix - 7, iy + 5, ix + 7, iy + 11, fill="#FFFFFF", stroke=TEAL, sw=1.5, rx=0)
    s.rect(ix - 7, iy + 17, ix + 7, iy + 23, fill="#FFFFFF", stroke=TEAL, sw=1.5, rx=0)
    cx = (x1 + x2) / 2
    s.text(cx, y1 + 28, stereo, size=16, fill=GREY)
    s.text(cx, y1 + 56, name, size=22, weight="bold", fill=INK)
    s.text(cx, y1 + 83, tech, size=17, fill=GREY, italic=True)
    if items:
        s.line([(x1, y1 + 100), (x2, y1 + 100)], color=TEAL, sw=1.4)
        s.lines(x1 + 22, y1 + 128, items, size=18, gap=28, fill=INK, anchor="start")
    return (x1, y1, x2, y2)


def ball(s, x, y, label, lx=0, ly=-20, anchor="middle"):
    s.add(f'<circle cx="{x}" cy="{y}" r="12" fill="#FFFFFF" stroke="{TEAL}" stroke-width="2.4"/>')
    for i, ln in enumerate(label if isinstance(label, list) else [label]):
        s.text(x + lx, y + ly + i * 20, ln, size=17, weight="bold", fill=TEAL, anchor=anchor,
               halo=True)


def components():
    s = SVG(1180, 1010)
    R = 12

    # legend
    s.rect(690, 25, 1135, 145, fill="#FFFFFF", stroke="#C9BFA9", sw=1.3, rx=6)
    s.line([(712, 65), (752, 65)], color=TEAL, sw=2.4)
    s.add(f'<circle cx="764" cy="65" r="12" fill="#FFFFFF" stroke="{TEAL}" stroke-width="2.4"/>')
    s.text(792, 71, "interface provided by a component", size=17, fill=INK, anchor="start")
    s.line([(712, 113), (774, 113)], dash="8 6", head="open")
    s.text(792, 119, "uses (depends on) an interface", size=17, fill=INK, anchor="start")

    # top row: web dashboard and the weather service
    component(s, 30, 30, 310, "Web Dashboard", "React + TypeScript")
    component(s, 350, 30, 650, "Open-Meteo", "weather forecast API", stereo="«external system»")

    # backend
    back = component(s, 300, 290, 750, "FastAPI Backend", "Python · FastAPI",
                     items=["Device gateway", "Control loop (every 15 min)", "Bill calculator",
                            "Scheduler (hourly weather, weekly retraining)", "Dashboard API"])
    yb = back[3]

    # IWeather: provided by Open-Meteo, used by the backend
    s.line([(500, 135), (500, 215 - R)], color=TEAL, sw=2.4)
    ball(s, 500, 215, "IWeather", lx=22, ly=6, anchor="start")
    s.line([(500, 290), (500, 215 + R)], dash="8 6", head="open")

    # IDashboard: provided by the backend, used by the web dashboard
    s.line([(300, 330), (170, 330), (170, 215 + R)], color=TEAL, sw=2.4)
    ball(s, 170, 215, "IDashboard (REST)", lx=22, ly=6, anchor="start")
    s.line([(170, 135), (170, 215 - R)], dash="8 6", head="open")

    # IDevice: provided by the backend, used by the firmware and the simulator
    s.line([(750, 410), (815 - R, 410)], color=TEAL, sw=2.4)
    ball(s, 815, 410, ["IDevice", "(HTTP/JSON)"], ly=-42)
    component(s, 915, 290, 1165, "ESP32 Firmware", "C++ · PlatformIO")
    component(s, 915, 440, 1165, "Simulator", "Python · virtual ESP32")
    for y in (342, 492):
        s.line([(915, y), (890, y), (890, 410), (815 + R, 410)], dash="8 6", head="open")

    # models, planner, database
    by, row1 = 625, 700
    component(s, 30, row1, 380, "Forecasting Models", "Moirai · MOMENT · TimesFM · XGBoost")
    component(s, 410, row1, 680, "Energy Planner", "Python · PuLP")
    component(s, 740, row1, 1060, "PostgreSQL", "relational database")
    for x, name in [(205, "IForecast"), (545, "IPlan")]:
        s.line([(x, row1), (x, by + R)], color=TEAL, sw=2.4)
        ball(s, x, by, name, lx=-20, ly=6, anchor="end")
    s.line([(900, row1), (900, by + R)], color=TEAL, sw=2.4)
    ball(s, 900, by, "SQL", lx=20, ly=-14, anchor="start")

    s.line([(330, yb), ball_edge(205, by, 330, yb)], dash="8 6", head="open")
    s.line([(545, yb), (545, by - R)], dash="8 6", head="open")
    s.line([(720, yb), ball_edge(900, by, 720, yb)], dash="8 6", head="open")

    # model trainer: uses SQL, updates the forecasting models
    tr = component(s, 30, 880, 380, "Model Trainer", "Python · runs weekly")
    s.line([(205, 880), (205, 805)], dash="8 6", head="open")
    s.text(217, 848, "«updates» weekly", size=17, fill=GREY, anchor="start")
    s.line([(380, 932), (1100, 932), (1100, by), (900 + R, by)], dash="8 6", head="open")

    s.save("component-diagram.svg")


if __name__ == "__main__":
    use_case()
    architecture()
    components()
