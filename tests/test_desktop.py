import wave

from pocket_companion.services import desktop


def test_chime_generates_local_volume_without_touching_audio_device(tmp_path, monkeypatch):
    class Audio:
        SND_FILENAME = 1
        SND_ASYNC = 2
        SND_NODEFAULT = 4
        played = []

        @classmethod
        def PlaySound(cls, path, options):
            cls.played.append((path, options))

    monkeypatch.setattr(desktop, "winsound", Audio)
    chime = desktop.Chime(tmp_path)
    chime.play(0)
    assert not Audio.played
    chime.play(20)
    chime.play(60)
    assert [flags for _, flags in Audio.played] == [7, 7]
    peaks = []
    for path, _ in Audio.played:
        with wave.open(path, "rb") as audio:
            assert audio.getframerate() == 16000
            peaks.append(max(memoryview(audio.readframes(audio.getnframes())).cast("h")))
    assert peaks[1] > peaks[0] > 0


def test_startup_reads_and_changes_only_current_user_value(monkeypatch):
    from contextlib import nullcontext

    class Registry:
        HKEY_CURRENT_USER = object()
        KEY_SET_VALUE = 2
        REG_SZ = 1
        values = {}

        @classmethod
        def OpenKey(cls, hive, path, *options):
            assert hive is cls.HKEY_CURRENT_USER and path == desktop.STARTUP_KEY
            return nullcontext(cls.values)

        CreateKey = OpenKey

        @staticmethod
        def QueryValueEx(key, name):
            if name not in key:
                raise FileNotFoundError
            return key[name], 1

        @staticmethod
        def SetValueEx(key, name, reserved, kind, content):
            key[name] = content

        @staticmethod
        def DeleteValue(key, name):
            if name not in key:
                raise FileNotFoundError
            del key[name]

    monkeypatch.setattr(desktop, "winreg", Registry)
    monkeypatch.setattr(desktop.sys, "frozen", True, raising=False)
    monkeypatch.setattr(desktop.sys, "executable", r"C:\Pocket Companion\PocketCompanion.exe")
    startup = desktop.Startup()
    assert startup.available and not startup.enabled()
    startup.set(True)
    assert startup.enabled()
    assert Registry.values[desktop.STARTUP_NAME] == '"C:\\Pocket Companion\\PocketCompanion.exe"'
    startup.set(False)
    assert not startup.enabled()
