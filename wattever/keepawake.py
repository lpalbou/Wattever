"""Keep the computer awake while a benchmark, evaluation or evaluation set runs.

A full evaluation runs for hours; the default sleep timer on Windows and macOS would suspend the helper and the
inference server mid-run. Only idle system sleep is prevented: the display may still turn off. Nothing is
changed in the power settings, and the request ends as soon as nothing runs or the helper stops.
"""
import subprocess
import sys
import threading

ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001


class KeepAwake:
    def __init__(self, busy, interval_s=20):
        self.busy, self.interval_s = busy, interval_s
        self.active, self.process = False, None
        self.stop_event = threading.Event()
        self.thread = None

    def start(self):
        if sys.platform not in ("win32", "darwin"): return self
        self.thread = threading.Thread(target=self._loop, name="wattever-keepawake", daemon=True)
        self.thread.start()
        return self

    def stop(self):
        self.stop_event.set()
        if self.thread: self.thread.join(timeout=2)
        self._release()

    def _loop(self):
        # SetThreadExecutionState is per thread: request and release from this thread only.
        while not self.stop_event.is_set():
            try:
                wanted = bool(self.busy())
            except Exception:  # A failing probe must not keep the machine awake forever.
                wanted = False
            if wanted and not self.active: self._hold()
            elif not wanted and self.active: self._release()
            self.stop_event.wait(self.interval_s)
        self._release()

    def _hold(self):
        try:
            if sys.platform == "win32":
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
            else:
                self.process = subprocess.Popen(["/usr/bin/caffeinate", "-i"], stdin=subprocess.DEVNULL,
                                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.active = True
        except (OSError, AttributeError):
            self.active = False

    def _release(self):
        if not self.active: return
        try:
            if sys.platform == "win32":
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
            elif self.process:
                self.process.terminate()
                try: self.process.wait(timeout=2)
                except subprocess.TimeoutExpired: self.process.kill()
        except (OSError, AttributeError):
            pass
        self.process, self.active = None, False
