"""Destination menu for the 4-button thumb pod (UP, DOWN, ACTION, BACK). No Qt here."""
from .places import CATEGORIES

SEARCH = "Search by name"
STOP_NAVIGATION = "Stop navigation"
MUTE, UNMUTE = "Mute voice", "Unmute voice"
MOVING_KMH = 5
MAX_TYPED = 24


class DestinationMenu:
    """States: closed -> "main" -> "list" (nearest) or "letters" <-> "results"."""

    def __init__(self, places):
        self.places = places
        self.state = None
        self.title = ""
        self.items = []      # strings, or Place objects in "list"/"results"
        self.index = 0
        self.typed = ""
        self.preview = []    # best matches shown beside the letters
        self.notice = ""
        self._where = (0.0, 0.0)
        self._navigating = False
        self.muted = None    # None hides the voice entry

    @property
    def is_open(self):
        return self.state is not None

    def _show(self, state, title, items):
        self.state, self.title, self.items, self.index, self.notice = state, title, items, 0, ""

    def open(self, lat, lon, navigating):
        self._where, self._navigating = (lat, lon), navigating
        extra = [STOP_NAVIGATION] if navigating else []
        if self.muted is not None:
            extra.append(UNMUTE if self.muted else MUTE)
        self._show("main", "GO TO", [*(f"Nearest {c if c.isupper() else c.lower()}" for c in CATEGORIES), SEARCH, *extra])

    def close(self):
        self.state = None

    def move(self, step):
        if self.items:
            self.index = (self.index + step) % len(self.items)

    def _letters(self):
        self.preview = self.places.search(self.typed, *self._where, limit=20)
        done = ["OK"] if self.preview else []
        delete = ["DEL"] if self.typed else []
        letters = self.places.next_letters(self.typed) if len(self.typed) < MAX_TYPED else []
        self._show("letters", "SEARCH", letters + done + delete)

    def type(self, char):
        """One character, from the picker or a bench keyboard. Ignores dead ends."""
        if self.state == "letters" and char in self.places.next_letters(self.typed):
            self.typed += char
            self._letters()

    def delete(self):
        self.typed = self.typed[:-1]
        self._letters()

    def lock_if_moving(self, speed_kmh):
        """Spelling needs eyes off the road, so it closes once the bike moves."""
        if self.state == "letters" and speed_kmh > MOVING_KMH:
            self._show_main_again()
            self.notice = "Stop the bike to search by name"

    def _show_main_again(self):
        self.open(*self._where, self._navigating)

    def action(self, speed_kmh):
        """Returns the chosen Place, STOP_NAVIGATION, MUTE, UNMUTE, or None."""
        if not self.items:
            return None
        item = self.items[self.index]
        if self.state in ("list", "results"):
            self.close()
            return item
        if self.state == "letters":
            if item == "OK":
                self._show("results", f"\"{self.typed.strip().upper()}\"", self.preview)
            elif item == "DEL":
                self.delete()
            else:
                self.type(item)
            return None
        if item in (STOP_NAVIGATION, MUTE, UNMUTE):
            self.close()
            return item
        if item == SEARCH:
            if speed_kmh > MOVING_KMH:
                self.notice = "Stop the bike to search by name"
            else:
                self.typed = ""
                self._letters()
            return None
        category = list(CATEGORIES)[self.index]
        found = self.places.nearest(category, *self._where)
        if found:
            self._show("list", item.upper(), found)
        else:
            self.notice = "None in the offline map"
        return None

    def back(self):
        if self.state == "results":
            self._letters()
        elif self.state == "letters" and self.typed:
            self.delete()
        elif self.state == "main":
            self.close()
        else:
            self._show_main_again()
