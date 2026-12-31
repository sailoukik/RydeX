"""Speaks prompts with the offline Piper voice, on a worker thread.

Audio goes to the system's default output, which is the helmet intercom once it
is paired and selected.
"""
import logging
import shutil
import subprocess
import tempfile
import threading
import time
import wave
from collections import OrderedDict
from pathlib import Path

log = logging.getLogger(__name__)

STALE_S = 4.0          # a late instruction is worse than none
CACHE = 40
PLAYERS = (["pw-play"], ["paplay"], ["aplay", "-q"])


def find_player():
    for cmd in PLAYERS:
        if shutil.which(cmd[0]):
            return cmd
    raise FileNotFoundError("no audio player found (pw-play, paplay or aplay)")


def piper_voice(model):
    """Returns synth(text, wav_path). Slow to load, so call it off the UI thread."""
    from piper_tts import PiperVoice
    voice = PiperVoice.load(str(model))

    def synth(text, path):
        with wave.open(str(path), "wb") as out:
            voice.synthesize_wav(text, out)
    return synth


class Speaker:
    """say() never blocks. Only the newest waiting sentence is kept."""

    def __init__(self, load_voice, player, clock=time.monotonic):
        self._load, self._player, self._clock = load_voice, player, clock
        self._cond = threading.Condition()
        self._next = None            # (text, time asked)
        self._prepare = None
        self._stop = False
        self._proc = None
        self._working = True         # also true while the voice is loading
        self._files = OrderedDict()  # text -> wav path
        self._dir = tempfile.TemporaryDirectory(prefix="rydex-voice-")
        self.muted = False
        self.error = ""
        self._thread = threading.Thread(target=self._run, name="speech", daemon=True)
        self._thread.start()

    @property
    def busy(self):
        with self._cond:
            return not self.muted and not self.error and bool(self._working or self._next)

    def say(self, text, urgent=False):
        with self._cond:
            if not self.muted:
                self._next = text, self._clock()
                if urgent and self._proc:
                    self._proc.terminate()
                self._cond.notify()

    def prepare(self, text):
        """Generate speech ahead of time so it starts instantly when needed."""
        with self._cond:
            if text not in self._files and text != self._prepare:
                self._prepare = text
                self._cond.notify()

    def set_muted(self, muted):
        with self._cond:
            self.muted = muted
            if muted:
                self._next = None
                if self._proc:
                    self._proc.terminate()

    def _file(self, synth, text):
        if text in self._files:
            self._files.move_to_end(text)
            return self._files[text]
        path = Path(self._dir.name) / f"{time.monotonic_ns()}.wav"
        synth(text, path)
        self._files[text] = path
        while len(self._files) > CACHE:
            self._files.popitem(last=False)[1].unlink(missing_ok=True)
        return path

    def _run(self):
        try:
            synth = self._load()
        except Exception as exc:  # the HUD must keep navigating without a voice
            log.warning("voice unavailable: %s", exc)
            self.error = str(exc) or type(exc).__name__
            return
        while True:
            with self._cond:
                self._working = False
                self._cond.wait_for(lambda: self._stop or self._next or self._prepare)
                if self._stop:
                    return
                job, self._next = self._next, None
                ahead = None
                if job is None:
                    ahead, self._prepare = self._prepare, None
                self._working = job is not None
            try:
                if ahead:
                    self._file(synth, ahead)
                    continue
                text, asked = job
                if self._clock() - asked > STALE_S:
                    continue
                path = self._file(synth, text)
                with self._cond:
                    if self._stop or self.muted or self._clock() - asked > STALE_S:
                        continue
                    self._proc = subprocess.Popen([*self._player, str(path)],
                                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                try:
                    self._proc.wait(20)
                except subprocess.TimeoutExpired:  # e.g. the helmet vanished mid-sentence
                    self._proc.kill()
                    self._proc.wait()
                with self._cond:
                    self._proc = None
            except Exception:
                log.exception("could not speak")

    def close(self):
        with self._cond:
            self._stop = True
            if self._proc:
                self._proc.terminate()
            self._cond.notify()
        self._thread.join(3)
        self._dir.cleanup()
