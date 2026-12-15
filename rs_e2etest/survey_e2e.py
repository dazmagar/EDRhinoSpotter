"""E2E harness: scan points round the centre and the arrow to them. Checks and blind spots: survey.md.

Run from the plugin folder:  python rs_e2etest/survey_e2e.py
Writes rs_e2etest/out/<harness>/report.txt and 3 PNGs. Exit code 1 on a failure.
LOCALAPPDATA points at the run folder before rs_core loads; the db starts empty.
"""

import math
import os
import e2eout
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
OUT = e2eout.fresh(__file__)
os.makedirs(os.path.join(OUT, "RhinoSpotter", "db"))
os.environ["LOCALAPPDATA"] = OUT
sys.path.insert(0, PLUGIN)
sys.stdout.reconfigure(encoding="utf-8")

import tkinter as tk                                     # noqa: E402

from rs_core import coverage, coverstore, database, guide, spotmark    # noqa: E402
from rs_ui import hotkey, minimap, overlay               # noqa: E402

assert database.PATH.startswith(OUT), database.PATH

BODY = "E2E Survey B 1 a"
RADIUS = 2_082_921.75
LAT, LON = 79.69, -101.54        # high latitude: a degree of longitude is 0.18 of one of latitude
SRV_FLAGS = coverage.IN_SRV | 0x200000
SHIP_FLAGS = 0x01000000 | 0x200000
INNER, OUTER = 3400.0, 5500.0


class Config:
    """EDMC's config as far as minimap and overlay read and write it."""

    def __init__(self, **values):
        self.values = values

    def get_bool(self, key, default=False):
        return self.values.get(key, default)

    get_str = get_int = get_bool

    def get_list(self, key, default=None):
        return self.values.get(key, default if default is not None else [])

    def set(self, key, value):
        self.values[key] = value


results = []
pictures = []                    # kwargs["survey"] and ship flag of every coverage.render call
now = {}                         # the Status.json the overlay reads
_render = coverage.render


def spy(*args, **kwargs):
    pictures.append((kwargs.get("survey", ()), args[9] if len(args) > 9 else False))
    return _render(*args, **kwargs)


coverage.render = spy
spotmark.read_status = lambda: dict(now)
overlay.game_focused = lambda: True
overlay._game_rect = lambda: (0, 0, 1920, 1080)
overlay.HERE_MS = 300
overlay.POLL_MS = 50


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))


def pump(seconds=0.2):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        root.update()
        time.sleep(0.02)


def at(x, y):
    """(lat, lon) of metres east and north of the centre; the harness's own arithmetic."""
    return (LAT + math.degrees(y / RADIUS),
            LON + math.degrees(x / (RADIUS * math.cos(math.radians(LAT)))))


def polar(metres, bearing):
    a = math.radians(bearing)
    return metres * math.sin(a), metres * math.cos(a)


def srv(x=0.0, y=0.0):
    lat, lon = at(x, y)
    return {"Flags": SRV_FLAGS, "BodyName": BODY, "Latitude": lat, "Longitude": lon,
            "PlanetRadius": RADIUS, "Heading": 0}


def ship(x=0.0, y=0.0, altitude=30.0):
    lat, lon = at(x, y)
    return {"Flags": SHIP_FLAGS, "Flags2": 0, "BodyName": BODY, "Latitude": lat,
            "Longitude": lon, "PlanetRadius": RADIUS, "Heading": 90, "Altitude": altitude}


def tick(status):
    now.clear()
    now.update(status)
    minimap.update(root, status)
    root.update()


def stops():
    """[(metres from the centre, bearing, state)] of the newest picture."""
    return [(round(math.hypot(x, y)), round(math.degrees(math.atan2(x, y))) % 360, state)
            for x, y, state in pictures[-1][0]]


def states():
    return [state for _, _, state in stops()]


def map_texts():
    c = minimap._canvas
    return [c.itemcget(i, "text") for i in c.find_all() if c.type(i) == "text"]


def arrow_texts():
    c = overlay._canvas
    return [c.itemcget(i, "text") for i in c.find_all() if c.type(i) == "text"] if c else []


def press(key, *args):
    key(*args)
    tick(dict(now))


def target():
    return minimap._survey_target or {}


def away(status):
    """Great-circle metres from `status` to the guide's target."""
    return guide.distance(status["Latitude"], status["Longitude"],
                          target()["latitude"], target()["longitude"], RADIUS)


def grab(name):
    minimap._photo.write(os.path.join(OUT, name + ".png"), format="png")


root = tk.Tk()
root.withdraw()
minimap.config = hotkey.config = overlay.config = Config(**{minimap.KEEP_KEY: True,
                                                            minimap.CORNER_KEY: "top right"})

try:
    # 1. no centre yet
    tick(srv())
    tick(srv(0.0, 300.0))
    press(minimap.survey_here)
    check("1 no centre: no stops, the hint says set center",
          stops() == [] and minimap._hint() == "scan points: set center", f"{stops()} {minimap._hint()!r}")
    press(minimap.survey_guide, root)
    check("1 no stops: guide key starts nothing, hint names the scan points key",
          not overlay.guiding() and minimap._hint() == "no scan points: Ctrl+Alt+S",
          repr(minimap._hint()))
    minimap._notice = None

    # 2. first press
    tick(srv())
    minimap.center_here()
    press(minimap.survey_here)
    want = [(3400, b, "todo") for b in (0, 60, 120, 180, 240, 300)]
    check("2 first press: six stops at 3.4 km, north first, none done", stops() == want, f"{stops()}")
    rows = map_texts()
    check("2 the map names both keys", "Ctrl+Alt+S scan points" in rows and "Ctrl+Alt+G guide" in rows,
          f"{rows}")
    grab("six")

    # 3. the next presses
    press(minimap.survey_here)
    second = stops()
    press(minimap.survey_here)
    third = stops()
    check("3 second press: six more at 5.5 km, turned 30 degrees",
          second[:6] == want and second[6:] == [(5500, b, "todo") for b in (30, 90, 150, 210, 270, 330)],
          f"{second[6:]}")
    check("3 third press: six more at 5.5 km, in line with the inner six",
          third[:12] == second and third[12:] == [(5500, b, "todo") for b in (0, 60, 120, 180, 240, 300)],
          f"{third[12:]}")
    grab("eighteen")
    press(minimap.survey_here)
    none = stops()
    press(minimap.survey_here)
    check("3 fourth press: none; fifth: six again", none == [] and stops() == want, f"{none} {stops()}")

    # 4. saved with the map
    minimap._writes.flush()
    saved = dict(coverstore.maps(BODY))
    check("4 saved with the map", len(saved) == 1 and next(iter(saved.values())).get("survey") == 1,
          f"{[(n, d.get('survey'), d.get('survey_done')) for n, d in saved.items()]}")

    # 5. guide
    tick(srv(0.0, 100.0))
    press(minimap.survey_guide, root)
    pump(0.3)
    check("5 guide key: arrow up on the nearest stop, 3.3 km north",
          overlay.guiding() and target().get("survey") == 0 and abs(away(now) - 3300) < 30
          and target().get("caption") == "scan point 1/6", f"{target()} {away(now) if target() else None}")
    check("5 the arrow shows the stop's number and the distance",
          "scan point 1/6" in arrow_texts() and "3.3 km" in arrow_texts(), f"{arrow_texts()}")
    check("5 that stop is drawn as the target", states() == ["target"] + ["todo"] * 5, f"{states()}")

    # 6. the ship arrives: HERE, and it stays
    tick(ship(*polar(INNER - 200, 0), altitude=300.0))
    pump(0.3)
    here = "HERE" in arrow_texts()
    pump(overlay.HERE_MS / 1000 + 0.5)
    check("6 ship 200 m from the stop: HERE, still up after HERE_MS",
          here and overlay.guiding() and "HERE" in arrow_texts(), f"{arrow_texts()}")
    check("6 the ship scans nothing: stop not done", states()[0] == "target", f"{states()}")
    check("6 ship under 2 km: the stops are on its map", pictures[-1][1] is True and len(stops()) == 6,
          f"ship={pictures[-1][1]} {len(stops())}")

    # 7. the Rhino comes out 400 m from the stop
    tick(srv(*polar(INNER - 400, 0)))
    pump(0.3)
    check("7 Rhino 400 m from the stop: done, arrow on the nearest one left",
          states()[0] == "done" and overlay.guiding() and target().get("survey") in (1, 5)
          and target().get("caption") == "scan point 2/6", f"{states()} {target()}")
    check("7 HERE is gone, the arrow points again", "HERE" not in arrow_texts(), f"{arrow_texts()}")
    grab("one_done")

    # 8. 600 m is not there
    next_stop = target()["survey"]
    tick(srv(*polar(INNER - 600, next_stop * 60)))
    check("8 Rhino 600 m from a stop: not done", states()[next_stop] == "target", f"{states()}")

    # 9. the guide key again: off
    press(minimap.survey_guide, root)
    check("9 guide key again: arrow down, no target drawn",
          not overlay.guiding() and "target" not in states(), f"{states()}")

    # 10. survives a restart
    minimap._writes.flush()
    minimap._coverage = minimap._saved = None
    minimap._in_srv = False
    tick(srv(*polar(1000, 60)))
    check("10 map loaded again: stops and the done one kept",
          states() == ["done"] + ["todo"] * 5, f"{states()}")

    # 11. the rest of the stops
    press(minimap.survey_guide, root)
    order = []
    for _ in range(5):
        order.append(target().get("survey"))
        tick(srv(*polar(INNER, order[-1] * 60)))
    pump(0.3)
    check("11 every stop visited once, nearest first", sorted(order) == [1, 2, 3, 4, 5]
          and order[0] == 1, f"{order}")
    check("11 after the last: arrow down, the hint says done",
          not overlay.guiding() and minimap._hint() == "all scan points done"
          and states() == ["done"] * 6, f"{minimap._hint()!r} {states()}")
    press(minimap.survey_guide, root)
    check("11 guide key with every stop done: no arrow", not overlay.guiding())

    # 12. a ring taken away under the arrow
    press(minimap.survey_here)                           # 12 stops
    press(minimap.survey_guide, root)
    outer = target().get("survey")
    press(minimap.survey_here)                           # 18
    still = overlay.guiding()
    press(minimap.survey_here)                           # none
    check("12 arrow on an outer stop: kept on a ring more, down when the stops go",
          outer is not None and outer >= 6 and still and not overlay.guiding() and stops() == [],
          f"outer {outer} still {still}")

    # 13. border
    tick(srv(*polar(4000, 45)))
    minimap.border_here()
    presses = []
    for _ in range(3):
        press(minimap.survey_here)
        presses.append(len(stops()))
    check("13 border at 4 km: only the inner six are offered", presses == [6, 0, 6], f"{presses}")
    tick(srv(*polar(3000, 45)))
    minimap.border_here()
    press(minimap.survey_here)
    check("13 border at 3 km: no stops, the hint says why",
          stops() == [] and minimap._hint() == "border too near for scan points",
          f"{stops()} {minimap._hint()!r}")

    # 14. a new centre
    tick(srv(*polar(3900, 45)))
    minimap.border_here()
    tick(dict(now))
    done_before = states().count("done")
    tick(srv(200.0, 0.0))
    minimap.center_here()
    tick(dict(now))
    check("14 border back at 3.9 km: the six stops are back, still done; new centre: none done",
          done_before == 6 and states() == ["todo"] * 6, f"{done_before} -> {states()}")
except Exception:
    check("harness ran without an exception", False, traceback.format_exc())
finally:
    overlay.stop()
    root.destroy()

lines = [f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else "")
         for name, ok, detail in results]
summary = f"{sum(ok for _, ok, _ in results)}/{len(results)} passed"
with open(os.path.join(OUT, "report.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines + [summary]) + "\n")
print("\n".join(lines + [summary, f"out: {os.path.relpath(OUT, PLUGIN)}"]))
sys.exit(0 if all(ok for _, ok, _ in results) else 1)
