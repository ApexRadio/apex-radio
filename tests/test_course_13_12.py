"""Course du 13/12 (Watkins Glen, en ligne) : briefing « course de 2 minutes », pneus neufs refusés au stand."""

import pitmenu


def _line(pmc, name, texts, cur):
    return {"PMC Value": pmc, "name": name, "currentSetting": cur, "settings": [{"text": t} for t in texts]}


TY = ["Aucun changement", "Neuf Medium ", "Neuf Mouillé ", "INVALID"]


def test_resume_tires_ignore_si_les_4_roues_sont_bonnes():
    new = [_line(8, "TIRES:", TY + ["x"], 1)] + [_line(p, n, TY, 1) for p, n in zip(pitmenu.WHEELS, pitmenu.WHEEL_NAMES)]
    check = [_line(8, "TIRES:", TY + ["x"], 4)] + [_line(p, n, TY, 1) for p, n in zip(pitmenu.WHEELS, pitmenu.WHEEL_NAMES)]
    assert pitmenu._mismatches(new, check)[0] == []


def test_texte_compare_pas_le_numero():
    new = [_line(13, "FL TIRE:", TY, 1)]
    check = [_line(13, "FL TIRE:", ["Aucun changement", "Utilisé Medium", "Neuf Medium", "Neuf Mouillé"], 2)]
    assert pitmenu._mismatches(new, check)[0] == []


def test_arriere_refuse():
    new = [_line(p, n, TY, 1) for p, n in zip(pitmenu.WHEELS, pitmenu.WHEEL_NAMES)]
    check = [_line(p, n, TY, 1 if k < 2 else 0) for k, (p, n) in enumerate(zip(pitmenu.WHEELS, pitmenu.WHEEL_NAMES))]
    bad, detail = pitmenu._mismatches(new, check)
    assert bad == ["RL TIRE:", "RR TIRE:"] and detail["RL TIRE:"] == ("Neuf Medium", "Aucun changement", True)
    assert pitmenu._wheels_said(bad) == "l'arrière"


def test_briefing_ignore_le_compte_a_rebours():
    import tactics
    from telemetry import Snapshot

    t = tactics.FuelBook.__new__(tactics.FuelBook)
    s = Snapshot()
    s.session, s.time_left, s.max_laps, s.game_phase = "course", 120.0, None, 3
    t.need = lambda s: {"laps": 85, "stop": True, "litres": 230, "cap": 75, "energy": None}
    t._mine = lambda s: {"race_min": 150}
    t._stops = lambda s, n: None
    t.weather = None
    out = t.briefing(s)
    assert "2 minutes" not in out and "150 minutes" in out
