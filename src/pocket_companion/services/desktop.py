import math
import struct
import subprocess
import sys
import wave

if sys.platform == "win32":
    import winreg
    import winsound
else:
    winreg = None
    winsound = None

STARTUP_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_NAME = "PocketCompanion"


class Startup:
    @property
    def available(self):
        return winreg is not None and getattr(sys, "frozen", False)

    def enabled(self):
        if not self.available:
            return False
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY) as key:
                winreg.QueryValueEx(key, STARTUP_NAME)
            return True
        except FileNotFoundError:
            return False

    def set(self, enabled):
        if not self.available:
            return
        if enabled:
            # Run values require an explicitly quoted executable even if its path has no spaces.
            command = subprocess.list2cmdline([sys.executable])
            if not command.startswith('"'):
                command = f'"{command}"'
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY) as key:
                winreg.SetValueEx(key, STARTUP_NAME, 0, winreg.REG_SZ, command)
        else:
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY, 0, winreg.KEY_SET_VALUE) as key:
                    winreg.DeleteValue(key, STARTUP_NAME)
            except FileNotFoundError:
                pass


class Chime:
    def __init__(self, directory):
        self.directory = directory

    def play(self, volume):
        if winsound is None or volume <= 0:
            return
        path = self.directory / f"chime-{volume}.wav"
        try:
            if not path.exists():
                with wave.open(str(path), "wb") as audio:
                    audio.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
                    samples = bytearray()
                    for frequency in (523.25, 659.25):
                        for index in range(1120):
                            decay = math.sin(math.pi * index / 1120) ** 2
                            sample = math.sin(math.tau * frequency * index / 16000) * decay
                            samples.extend(struct.pack("<h", round(sample * volume * 150)))
                    audio.writeframes(samples)
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except (OSError, RuntimeError, wave.Error):
            return
