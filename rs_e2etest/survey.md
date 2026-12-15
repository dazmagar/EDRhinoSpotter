# E2E: scan points round the centre, and the arrow to them

Harness: `rs_e2etest/survey_e2e.py`. One process, a withdrawn Tk root,
`minimap.update` fed Status.json dicts, an empty db. Output:
`rs_e2etest/out/<harness>/report.txt` and 3 PNGs of the map; exit 1 on a failure.

    python rs_e2etest/survey_e2e.py

Asked 2026-12-15, on the surface with the centre set: the map shows where to
drive rings, not where to land for an airborne survey. A key puts the stops of
CMDR Armchair's hexagon pattern (Rhino Field Guide v0.8, 4.3) round the centre,
six more per press: 3.4 km, 5.5 km turned 30 degrees, 5.5 km in line. A second
key points the guide arrow at the nearest stop not done; a stop is done once
the Rhino has been within 500 m of it, and the arrow moves on by itself.

## Ways it can fail

- Stops without a centre, or round the droppoint.
- A press replaces the stops instead of adding six; the fourth does not clear.
- The outer hexagon is not turned, so its stops sit behind the inner ones.
- Stops drawn at the wrong scale at 79 degrees north, where a degree of
  longitude is a fifth of a degree of latitude.
- Lost on an EDMC restart: stops or the done ones not in the saved map.
- The arrow goes to the first stop of the list, not the nearest.
- HERE closes the arrow after 10 s, as it does for a bookmark, before the
  Rhino is out.
- The ship flying over a stop marks it done; nothing was scanned.
- The Rhino out at the stop does not mark it, or the arrow stays on it.
- After the last stop the arrow stays on HERE for good.
- A ring taken away leaves the arrow on a stop that is no longer drawn.
- Stops past the border, where nothing is painted.
- A new centre keeps the done marks of the old stops.

## What the harness replaces, and what that hides

| Replaced | By | Failures it cannot see |
|---|---|---|
| EDMC, the hotkey thread | the handlers called directly | RegisterHotKey refusing Ctrl+Alt+S or G |
| Status.json | dicts handed to `minimap.update`, `spotmark.read_status` patched | a torn read, Heading -1 |
| the game window | `overlay.game_focused` True, a fixed rect | alt-tab, minimised |
| the screen | `coverage.render`'s arguments, the canvas texts, the Tk photo | what is on the monitor |
| flying | positions set, not flown | altitude over 2 km (no lat/lon, map down) |

## Checks

1. No centre: no stops, hint "scan points: set center"; the guide key starts
   nothing and names the scan points key.
2. First press: six stops at 3.4 km, bearings 0-300, none done; the map's
   fourth key row names both keys.
3. Second and third press: six at 5.5 km on 30-330, six at 5.5 km on 0-300, the
   earlier ones unchanged; fourth: none; fifth: six.
4. The saved map carries `survey`.
5. Guide key 100 m north of the centre: arrow on stop 0, 3.3 km away by great
   circle, caption "scan point 1/6", that stop drawn as the target.
6. Ship 200 m from the stop: HERE, still up after HERE_MS; the stop is not
   done; the ship's map shows the stops.
7. Rhino 400 m from the stop: done, arrow on the nearest one left, "2/6".
8. Rhino 600 m from a stop: not done.
9. Guide key again: arrow down, no target drawn.
10. Map dropped from memory and loaded from the db: stops and the done one kept.
11. The other five visited in the order the arrow gives, nearest first; after
    the last the arrow is down and the hint says done; the guide key then
    starts nothing.
12. Arrow on an outer stop: kept when a ring is added, down when the stops go.
13. Border at 4 km: presses give 6, 0, 6. Border at 3 km: none, and the hint.
14. Border back at 3.9 km: the six are back, still done. New centre: none done.
