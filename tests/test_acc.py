"""ACC : structures de la mémoire partagée et conversion vers le Snapshot d'Apex (sans le jeu)."""

import ctypes as C

import acc


def _put(arr, text):
    for k, ch in enumerate(text):
        arr[k] = ord(ch)


def test_tailles_et_textes():
    assert C.sizeof(acc.Physics) == 800 and C.sizeof(acc.Static) == 820
    assert C.sizeof(acc.Graphics) > 1500
    a = (C.c_uint16 * 33)()
    _put(a, "spa")
    assert acc._txt(a) == "spa"
    assert acc.track_name("spa") == "Spa-Francorchamps" and acc.track_name("new_track") == "New Track"
    assert acc.car_class("porsche_718_cayman_gt4_mr") == "GT4" and acc.car_class("ferrari_296_gt3") == "GT3"


def test_lecture(monkeypatch):
    src = acc.ACCSource()
    g, p, st = acc.Graphics(), acc.Physics(), acc.Static()
    g.status, g.session, g.activeCars, g.position = 2, 2, 2, 1
    g.completedLaps, g.iLastTime, g.iBestTime, g.iCurrentTime = 3, 100_000, 99_500, 50_000
    g.normalizedCarPosition, g.isValidLap, g.GlobalGreen, g.sessionTimeLeft = 0.5, 1, 1, 600_000.0
    g.playerCarID, g.carID[0], g.carID[1] = 7, 7, 9
    g.carCoordinates[0][0], g.carCoordinates[1][0] = 10.0, 30.0
    g.gapBehind = 1500
    p.fuel, p.speedKmh, p.gear = 40.0, 180.0, 5
    p.carDamage[0] = 20.0
    st.maxFuel, st.isTimedRace, st.trackSplineLength = 120.0, 1, 7000.0
    _put(st.track, "monza")
    _put(st.carModel, "bmw_m4_gt3")
    pages = {acc.Graphics: g, acc.Physics: p, acc.Static: st}

    class Pg:
        def read(self, cls):
            return pages[cls]

    src.pages = {k: Pg() for k in ("physics", "graphics", "static")}
    monkeypatch.setattr(src, "alive", lambda: True)
    s = src.read()
    assert s.game == "acc" and s.track == "Monza (ACC)" and s.car_class == "GT3" and s.car == "BMW M4 GT3"
    assert s.session == "course" and s.game_phase == 5 and s.time_left == 600.0
    assert s.laps_done == 3 and s.best_lap == 99.5 and s.fuel == 40.0 and s.gear == 4
    assert s.dents[0] == 2 and s.gap_behind == 1.5 and len(s.cars) == 2


def test_champs_utilises_existent():
    """15/12 : « Graphics has no attribute status » (le test posait l'attribut lui-même, sans erreur)."""
    import re
    from pathlib import Path

    src = Path(acc.__file__).read_text(encoding="utf-8")
    for var, cls in (("g", acc.Graphics), ("p", acc.Physics), ("st", acc.Static)):
        names = {f[0] for f in cls._fields_}
        used = set(re.findall(rf"\b{var}\.([A-Za-z_]\w*)", src))
        assert used <= names, (var, used - names)


def test_essence_zero_en_quittant(monkeypatch):
    src = acc.ACCSource()
    g, p, st = acc.Graphics(), acc.Physics(), acc.Static()
    g.status, st.maxFuel = 2, 120.0
    pages = {acc.Graphics: g, acc.Physics: p, acc.Static: st}

    class Pg:
        def read(self, cls):
            return pages[cls]

    src.pages = {k: Pg() for k in ("physics", "graphics", "static")}
    monkeypatch.setattr(src, "alive", lambda: True)
    assert not src.read().on_track
