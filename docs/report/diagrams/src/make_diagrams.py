"""Draw the three report diagrams for Tawfeer as SVG files.

Run:  python3 docs/report/diagrams/src/make_diagrams.py
It writes use-case-diagram.svg, block-diagram.svg and component-diagram.svg
next to this file. Uses the Python standard library only.

Each diagram is sized for a full landscape A4 page in the report (about 9.3 in
wide), so the text prints at 7 pt or more.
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
# 1. Use case diagram
# =====================================================================
def use_case():
    s = SVG(1760, 1070)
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

    def dep(a, b, label, at=0.3, side=None):
        """Dashed «include»/«extend» arrow from use case a to use case b."""
        ax, bx = UC[a][0], UC[b][0]
        if abs(ax - bx) > 50:          # different columns: tip to tip
            pa = tip(a, "left" if bx < ax else "right")
            pb = tip(b, "right" if bx < ax else "left")
        else:                           # same column: border to border
            pa = ell_edge(*UC[a], *centre(b))
            pb = ell_edge(*UC[b], *centre(a))
        s.line([pa, pb], dash="8 6", head="open")
        lx = pb[0] + (pa[0] - pb[0]) * at
        ly = pb[1] + (pa[1] - pb[1]) * at
        if side == "right":
            s.text(lx + 12, ly + 6, label, size=16, fill=GREY, anchor="start")
            return
        ang = math.degrees(math.atan2(pa[1] - pb[1], pa[0] - pb[0]))
        if ang > 90:
            ang -= 180
        elif ang < -90:
            ang += 180
        s.add(f'<g transform="rotate({ang:.1f} {lx:.1f} {ly:.1f})">')
        s.text(lx, ly - 6, label, size=16, fill=GREY, halo=True)
        s.add("</g>")

    # system boundary
    s.rect(190, 12, 1455, 1058, fill="#FFFFFF", stroke=INK, sw=2.2, rx=6)
    s.text(822, 48, "Tawfeer — Smart Energy Management System", size=24, weight="bold",
           fill=TEAL)

    # column A: homeowner use cases
    A, WA = 400, 345
    for key, y, name in [("UC1", 115, "Log In"), ("UC2", 200, "View Dashboard"),
                         ("UC3", 285, "Monitor Live Energy"),
                         ("UC4", 370, "View Energy Forecasts"),
                         ("UC5", 455, "View Bill & Savings"), ("UC6", 540, "View AI Decisions"),
                         ("UC7", 665, "View Decision Explanation"),
                         ("UC8", 770, "View Performance Comparison")]:
        uc(key, A, y, WA, name, key)

    # column B: included / extending sub use cases
    B, WB = 790, 350
    uc("VAL", B, 115, WB, "Validate & Store Readings", fill="#FFFFFF")
    uc("SAFE", B, 255, WB, "Apply Local Safety Rules", fill="#FFFFFF")
    uc("BACK", B, 325, WB, "Run Backup Model (later)", fill="#FFFFFF")
    inc10 = ["Forecast Solar Energy", "Forecast Home Usage", "Predict Battery State",
             "Forecast Grid Availability", "Optimize Energy Cost", "Manage Battery Charging",
             "Schedule Flexible Devices", "Keep Critical Devices Powered"]
    for i, name in enumerate(inc10):
        uc(f"P{i}", B, 430 + i * 63, WB, name, fill="#FFFFFF")
    uc("VER", B, 925, WB, "Validate New Model Version", fill="#FFFFFF")

    # column C: system-side use cases
    C, WC = 1265, 320
    uc("UC9", C, 115, WC, "Send Sensor Data", "UC9")
    uc("UC11", C, 195, WC, "Receive Control Commands", "UC11")
    uc("UC12", C, 275, WC, "Control Home Devices", "UC12")
    uc("UC13", C, 355, WC, "Maintain Local Operation", "UC13")
    uc("UC10", C, 650, WC, "Generate Energy Plan", "UC10", note="every 15 min")
    uc("UC14", C, 925, WC, "Retrain AI Models", "UC14", note="weekly")
    uc("UC15", C, 1005, WC, "Fetch Weather Forecast", "UC15", note="hourly")

    # include / extend relations
    dep("UC9", "VAL", "«include»", at=0.5)
    dep("UC13", "SAFE", "«include»", at=0.3)
    dep("BACK", "UC13", "«extend»", at=0.5)
    # UC10's eight includes share one trunk (UML shorthand for several dependencies)
    src = tip("UC10", "left")
    trunk = (src[0] + tip("P0", "right")[0]) / 2
    for i in range(len(inc10)):
        tx, ty = tip(f"P{i}", "right")
        s.line([src, (trunk, src[1]), (trunk, ty), (tx, ty)], dash="8 6", head="open")
    s.text((src[0] + trunk) / 2 + 2, src[1] - 10, "«include»", size=15, fill=GREY, halo=True)
    dep("UC14", "VER", "«include»", at=0.5)
    dep("UC7", "UC6", "«extend»", at=0.5, side="right")

    # note: login precondition
    s.rect(240, 870, 555, 950, fill=SAND, stroke=GREY, sw=1.4, rx=2)
    s.lines(397, 903, ["UC2 – UC8 need the homeowner", "to be logged in (UC1)."],
            size=17, fill=INK, gap=24)

    # actors
    hx, hy = 92, 440
    for k in ["UC1", "UC2", "UC3", "UC4", "UC5", "UC6", "UC8"]:
        assoc((hx + 28, hy - 20), k)
    s.rect(hx - 64, hy + 58, hx + 64, hy + 86, fill="#FFFFFF", stroke="none", sw=0, rx=0)
    s.stick(hx, hy, "Homeowner")

    def left_mid(box):
        return (box[0], (box[1] + box[3]) / 2)

    esp = s.actor_box(1615, 235, ["ESP32", "Controller"], "«device»")
    for k in ["UC9", "UC11", "UC12", "UC13"]:
        assoc(left_mid(esp), k)
    sch = s.actor_box(1615, 790, ["Scheduler"], "«timer»")
    for k in ["UC10", "UC14", "UC15"]:
        assoc(left_mid(sch), k)
    wea = s.actor_box(1615, 1000, ["Weather Service", "(Open-Meteo)"], "«external system»")
    assoc(left_mid(wea), "UC15")

    s.save("use-case-diagram.svg")


# =====================================================================
# 2. Architecture (block) diagram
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


def architecture():
    s = SVG(1760, 870)
    s.text(880, 38, "Tawfeer — System Architecture", size=26, weight="bold", fill=TEAL)

    zones = [(15, 445, "HOME  ·  12 V MODEL"), (590, 1290, "SERVER  ·  TEAM LAPTOP"),
             (1370, 1745, "OUTSIDE")]
    for x1, x2, name in zones:
        s.rect(x1, 60, x2, 785, fill=SAND, stroke="#C9BFA9", sw=1.6, rx=14, dash="8 6")
        s.text(x1 + 18, 88, name, size=16, weight="bold", fill=GREY, anchor="start")

    # home
    block(s, 40, 105, 420, "Sensors",
          ["INA219 ×4 — voltage & current", "BH1750 — light", "BME280 — air temp & humidity",
           "DS18B20 — battery temperature", "DS3231 — real-time clock"])
    block(s, 40, 360, 420, "ESP32 Controller",
          ["reads sensors · drives relays", "local safety rules"], h=115)
    block(s, 40, 540, 420, "Power & Devices",
          ["20 W panel + PWM controller", "12 V 7 Ah battery",
           "19 V adapter = “grid” (relay 1)", "XL4015 grid charger (relay 2)",
           "LED lamp (critical) · fan (flexible)"])
    s.flow([(230, 300), (230, 360)], "readings", dx=12, dy=6, anchor="start")
    s.flow([(230, 475), (230, 540)], "on / off", dx=12, dy=6, anchor="start")

    # server
    block(s, 615, 105, 915, "AI Prediction Models",
          ["Moirai · MOMENT", "TimesFM + XGBoost", "XGBoost (grid, decision)"],
          note="retrained weekly")
    block(s, 995, 105, 1265, "Energy Planner",
          ["PuLP optimizer", "24 h least-cost plan", "re-planned every 15 min"], h=170)
    block(s, 615, 360, 1265, "FastAPI Backend",
          ["device gateway · control loop · bill calculator",
           "scheduler · dashboard REST API"], h=115)
    block(s, 615, 565, 915, "Simulator",
          ["virtual ESP32 for testing", "real Damascus weather", "2022–2024"], dash="8 6")
    block(s, 995, 565, 1265, "PostgreSQL",
          ["readings · forecasts", "plans with reasons", "model versions · bills"])

    s.flow([(915, 190), (995, 190)], "forecasts", dy=-12)
    s.flow([(765, 360), (765, 275)], "input data", dx=12, dy=6, anchor="start")
    s.flow([(1130, 275), (1130, 360)], "plan + reason", dx=12, dy=6, anchor="start")
    s.flow([(1130, 475), (1130, 565)], "store / read", both=True, dx=12, dy=6, anchor="start")
    s.flow([(765, 475), (765, 565)], "same device API", both=True, dx=12, dy=6,
           anchor="start")

    # ESP32 <-> backend
    s.flow([(420, 395), (615, 395)], ["readings every 5 s", "HTTP / JSON"], dy=-36)
    s.flow([(615, 442), (420, 442)], ["commands + reason", "every 15 min"], dy=30)

    # outside
    block(s, 1395, 105, 1720, "Open-Meteo", ["weather forecast API"])
    block(s, 1395, 360, 1720, "Web Dashboard", ["React + TypeScript"], h=115)
    s.flow([(1395, 180), (1265, 370)], "hourly forecast", at=0.42, dx=14, dy=-2,
           anchor="start")
    s.flow([(1265, 417), (1395, 417)], "REST", both=True, dy=-12)
    s.stick(1557, 620, "Homeowner")
    s.line([(1557, 548), (1557, 475)], color=INK, sw=1.8)

    # legend
    s.flow([(30, 830), (95, 830)])
    s.text(108, 836, "data flow", size=17, fill=GREY, anchor="start")
    s.rect(255, 816, 310, 844, fill="#FFFFFF", stroke=TEAL, sw=2.4, rx=4, dash="8 6")
    s.text(324, 836, "used for testing before the hardware is ready", size=17, fill=GREY,
           anchor="start")

    s.save("block-diagram.svg")


# =====================================================================
# 3. Component diagram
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
    s.text(x + lx, y + ly, label, size=17, weight="bold", fill=TEAL, anchor=anchor, halo=True)


def components():
    s = SVG(1800, 950)
    R = 12

    # legend
    s.rect(20, 20, 480, 140, fill="#FFFFFF", stroke="#C9BFA9", sw=1.3, rx=6)
    s.line([(45, 60), (85, 60)], color=TEAL, sw=2.4)
    s.add(f'<circle cx="97" cy="60" r="12" fill="#FFFFFF" stroke="{TEAL}" stroke-width="2.4"/>')
    s.text(128, 66, "interface provided by a component", size=17, fill=INK, anchor="start")
    s.line([(45, 108), (107, 108)], dash="8 6", head="open")
    s.text(128, 114, "uses (depends on) an interface", size=17, fill=INK, anchor="start")

    # Open-Meteo
    component(s, 720, 25, 1080, "Open-Meteo", "weather forecast API",
              stereo="«external system»")
    s.line([(900, 130), (900, 210 - R)], color=TEAL, sw=2.4)
    ball(s, 900, 210, "IWeather", lx=22, ly=6, anchor="start")

    # backend
    back = component(s, 680, 295, 1120, "FastAPI Backend", "Python · FastAPI",
                     items=["Device gateway", "Control loop (every 15 min)", "Bill calculator",
                            "Scheduler (hourly weather, weekly retraining)", "Dashboard API"])
    s.line([(900, 295), (900, 210 + R)], dash="8 6", head="open")
    yb = back[3]

    # IDashboard
    yi = 440
    s.line([(680, yi), (580 + R, yi)], color=TEAL, sw=2.4)
    ball(s, 580, yi, "IDashboard (REST)", ly=-22)
    component(s, 30, yi - 52, 390, "Web Dashboard", "React + TypeScript")
    s.line([(390, yi), (580 - R, yi)], dash="8 6", head="open")

    # IDevice: firmware and simulator use the same interface
    s.line([(1120, yi), (1225 - R, yi)], color=TEAL, sw=2.4)
    ball(s, 1225, yi, "IDevice (HTTP/JSON)", ly=-22)
    component(s, 1450, 290, 1780, "ESP32 Firmware", "C++ · Arduino / PlatformIO")
    component(s, 1450, 485, 1780, "Simulator", "Python · virtual ESP32")
    for y in (342, 537):
        s.line([(1450, y), (1360, y), (1360, yi), (1225 + R, yi)], dash="8 6", head="open")

    # bottom row
    rowy1, by = 760, 680
    component(s, 175, rowy1, 625, "Forecasting Models", "Moirai · MOMENT · TimesFM · XGBoost")
    component(s, 685, rowy1, 995, "Energy Planner", "Python · PuLP")
    component(s, 1055, rowy1, 1385, "PostgreSQL", "relational database")
    tr = component(s, 1450, rowy1, 1780, "Model Trainer", "Python · runs weekly")
    rowy2 = tr[3]

    for x, name in [(400, "IForecast"), (840, "IPlan"), (1220, "SQL")]:
        s.line([(x, rowy1), (x, by + R)], color=TEAL, sw=2.4)
        ball(s, x, by, name, lx=-20, ly=6, anchor="end")

    # backend uses IForecast, IPlan, SQL
    s.line([(720, yb), ball_edge(400, by, 720, yb)], dash="8 6", head="open")
    s.line([(840, yb), (840, by - R)], dash="8 6", head="open")
    s.line([(1090, yb), ball_edge(1220, by, 1090, yb)], dash="8 6", head="open")
    # trainer uses SQL and updates the forecasting models
    s.line([(1500, rowy1), (1500, by), (1220 + R, by)], dash="8 6", head="open")
    s.line([(1615, rowy2), (1615, 915), (400, 915), (400, rowy2)], dash="8 6", head="open")
    s.text(1008, 909, "«updates»  new model versions, weekly", size=17, fill=GREY, halo=True)

    s.save("component-diagram.svg")


if __name__ == "__main__":
    use_case()
    architecture()
    components()
