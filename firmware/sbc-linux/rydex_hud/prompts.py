"""Decides what to say and when. Pure logic: no audio, no Qt (see speech.py)."""
import re
from typing import NamedTuple

ORDINALS = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh"}
VERBS = {"left": "turn left", "right": "turn right", "slight left": "keep left",
         "slight right": "keep right", "sharp left": "turn sharp left",
         "sharp right": "turn sharp right", "uturn": "make a U-turn", "straight": "go straight"}
CHAIN_M = 150.0       # mention the turn after this one when it follows this closely
FAR, NEAR, NOW = 0, 1, 2


class Prompt(NamedTuple):
    text: str
    urgent: bool = False    # may interrupt whatever is being said


def spoken_road(name):
    """'NH163' -> 'N H 163', 'Zoo Park Rd' -> 'Zoo Park Road'"""
    name = name.split(" / ")[0]
    name = re.sub(r"\b([A-Z]{2,4})[ -]?(\d+)([A-Z]*)\b",
                  lambda m: " ".join([*m[1], m[2], *m[3]]), name)
    name = re.sub(r"\b(ORR|IRR|NH|SH)\b", lambda m: " ".join(m[1]), name)
    return re.sub(r"\b[Rr]d\b\.?", "Road", name)


def spoken_distance(m):
    if m >= 950:
        km = round(m / 1000, 1) if m < 9500 else round(m / 1000)
        return f"{km:g} kilometre{'' if km == 1 else 's'}"
    step = 100 if m >= 300 else 50
    return f"{max(50, round(m / step) * step)} metres"


def action(maneuver, with_road=True):
    """The instruction itself, e.g. 'turn left onto N H 163'."""
    turn, text = maneuver.turn, maneuver.text
    if turn == "arrive":
        return f"you will arrive at {spoken_road(text)}"
    if turn == "roundabout":
        m = re.match(r"Exit (\d+)(?:, (.+))?$", text)
        if not m:
            return "enter the roundabout"
        exit_no = ORDINALS.get(int(m[1]), f"number {m[1]}")
        road = f" onto {spoken_road(m[2])}" if m[2] and with_road else ""
        return f"at the roundabout, take the {exit_no} exit{road}"
    verb = VERBS.get(turn, "continue")
    if text == "Take the ramp":
        side = turn.rsplit(" ", 1)[-1]
        return "take the ramp" + (f" on the {side}" if side in ("left", "right") else "")
    if not text or text.endswith(" ahead") or not with_road:
        return verb
    return f"{verb} onto {spoken_road(text)}"


def sentence(text):
    return text[0].upper() + text[1:] + "."


class PromptPlanner:
    """Call update() every frame; it returns a Prompt, or None."""

    def __init__(self):
        self._route = None
        self._said = {}          # maneuver distance -> highest stage spoken
        self._off = False
        self._had_gps = None
        self._arrived = False
        self._error = ""

    @staticmethod
    def _stages(speed_kmh):
        """Distances for (far, near, now): time to react grows with speed."""
        v = speed_kmh / 3.6
        return (1000.0 if speed_kmh > 45 else 500.0, max(150.0, v * 14), max(25.0, v * 4))

    def _following(self, route, maneuver):
        for m in route.maneuvers:
            if maneuver.dist < m.dist <= maneuver.dist + CHAIN_M and m.turn != "arrive":
                return m
        return None

    def now_text(self, route, maneuver):
        """The last-moment instruction; exposed so speech can be prepared early."""
        if maneuver.turn == "arrive":
            return None
        after = self._following(route, maneuver)
        then = f", then {action(after, with_road=False)}" if after else ""
        return sentence(action(maneuver, with_road=False) + then)

    def update(self, route, progress, speed_kmh, error="", gps_ok=None, busy=False):
        """busy: something is being spoken. Ordinary prompts then wait, so that the
        distance they mention is still right when they are finally said."""
        if busy:
            return self._turn_now(route, progress, speed_kmh, gps_ok)
        text = self._ordinary(route, progress, speed_kmh, error, gps_ok)
        if text:
            return Prompt(text)
        return self._turn_now(route, progress, speed_kmh, gps_ok)

    def _turn_now(self, route, progress, speed_kmh, gps_ok):
        if route is None or route is not self._route or progress is None or gps_ok is False:
            return None
        m = progress.next
        if m is None or m.turn == "arrive" or progress.off_route or self._said.get(m.dist, -1) >= NOW:
            return None
        if progress.to_next > self._stages(speed_kmh)[NOW]:
            return None
        self._said[m.dist] = NOW
        return Prompt(self.now_text(route, m), urgent=True)

    def _ordinary(self, route, progress, speed_kmh, error, gps_ok):
        gps_lost = self._had_gps and gps_ok is False
        if gps_ok is not None:
            self._had_gps = gps_ok
        if gps_lost:
            return "GPS signal lost."
        if error != self._error:
            self._error = error
            if error:
                return "Sorry, no route found."
        if route is None:
            self._route = None
            return None
        if route is not self._route:
            first, self._route = self._route is None, route
            self._said, self._off, self._arrived = {}, False, False
            if not first:
                return "New route."
            return sentence(f"starting route to {spoken_road(route.name)}, {spoken_distance(route.length)}"
                            if route.name else f"starting route, {spoken_distance(route.length)}")
        if progress is None or gps_ok is False:
            return None
        if progress.off_route:
            if not self._off:
                self._off = True
                return "You have left the route."
            return None
        self._off = False
        if progress.remaining < 30:
            if not self._arrived:
                self._arrived = True
                return "You have arrived."
            return None
        m = progress.next
        if m is None:
            return None
        far, near, now = self._stages(speed_kmh)
        d = progress.to_next
        if d <= now and m.turn != "arrive":
            return None  # _turn_now handles it
        stage = NEAR if d <= near else FAR if d <= far else None
        if stage is None or self._said.get(m.dist, -1) >= stage:
            return None
        # The far call is pointless when the near one follows almost at once.
        if stage == FAR and d < near + 200:
            return None
        # Likewise, do not start a sentence that "turn now" would cut off.
        if stage == NEAR and m.turn != "arrive" and d < now + 4 * speed_kmh / 3.6:
            return None
        self._said[m.dist] = stage
        after = self._following(route, m) if stage == NEAR else None
        then = f", then {action(after, with_road=False)}" if after else ""
        return sentence(f"in {spoken_distance(d)}, {action(m)}{then}")
