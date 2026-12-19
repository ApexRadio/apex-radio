"""Débrief : un arrêt au stand est compté même si le jeu ne signale pas la voie des stands
(retour d'un pilote, 19/12 : arrêt avec plein, débrief « 0 arrêt »)."""

import debrief
from telemetry import Snapshot


def _snap(**kw):
    s = Snapshot()
    s.on_track, s.track, s.car, s.session, s.session_code = True, "Le Mans", "Oreca 07", "course", 10
    for k, v in kw.items():
        setattr(s, k, v)
    return s


def _course(tmp_path, monkeypatch, plein_au_tour=3, compteur=False):
    monkeypatch.setattr(debrief, "DIR", tmp_path)
    r = debrief.Recorder()
    fuel, laps, stops = 60.0, 0, 0
    for lap in range(1, 6):
        for k in range(10):
            if lap == plein_au_tour and k == 5:
                fuel = 70.0  # plein pendant l'arrêt
                stops += 1 if compteur else 0
            else:
                fuel -= 0.3
            r.update(_snap(laps_done=laps, fuel=fuel, pit_stops=stops, in_pits=False), None, None, None)
        laps += 1
        r.update(_snap(laps_done=laps, last_lap=200.0, fuel=fuel, pit_stops=stops, in_pits=False), None, None, None)
    return r.data


def test_plein_compte_comme_arret(tmp_path, monkeypatch):
    d = _course(tmp_path, monkeypatch)
    assert [l["n"] for l in d["laps"] if l["pit"]] == [3]
    assert "1 arrêt" in debrief.summary_text(d) or "1 stop" in debrief.summary_text(d)


def test_compteur_du_jeu(tmp_path, monkeypatch):
    d = _course(tmp_path, monkeypatch, compteur=True)
    assert [l["n"] for l in d["laps"] if l["pit"]] == [3]


def test_pas_d_arret_sans_plein(tmp_path, monkeypatch):
    d = _course(tmp_path, monkeypatch, plein_au_tour=99)
    assert not any(l["pit"] for l in d["laps"])
