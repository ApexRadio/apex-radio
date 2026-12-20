"""20/12 (6 h en LMP2) : « Hypercar qui arrive derrière, 5 secondes » 66 fois. Une fois toutes les 3 minutes au plus."""

from types import SimpleNamespace as NS

from alerts import Traffic


def _pass(t, cid, now, said):
    me = {"me": True, "c": "LMP2", "cls": "LMP2", "f": 0.5, "laps": 50}
    for f in (0.44, 0.455):  # 6 s puis 4,5 s derrière : elle franchit les 5 s
        hc = {"id": cid, "c": "HY", "cls": "Hypercar", "f": f, "laps": 52}
        s = NS(track_len=1000.0, cars=[me, hc])
        t._faster_behind(s, me, {"HY": 95.0, "LMP2": 100.0}, 100.0, 10.0, now, lambda _k, m, **kw: said.append(m))
        now += 1


def test_hypercar_pas_en_boucle():
    t = Traffic()
    said = []
    _pass(t, 1, 1000.0, said)
    _pass(t, 2, 1030.0, said)  # une autre Hypercar 30 s plus tard : rien
    assert len(said) == 1 and "Hypercar" in said[0]
    _pass(t, 3, 1200.0, said)  # 3 minutes plus tard : de nouveau
    assert len(said) == 2
