"""29/12 (Papy, LMU : « L'aileron à 12 », pas compris) : l'aileron arrière se règle au stand, à la voix."""

import i18n
import pitmenu
import questions as q
from strategy import Plan
from telemetry import Snapshot

# la ligne du menu des stands de LMU lue dans son journal (Lexus RC F GT3)
ITEM = {
    "name": "R WING:",
    "PMC Value": 20,
    "currentSetting": 3,
    "settings": [
        {"text": t} for t in ("6.3 deg (-3)", "7.3 deg (-2)", "8.3 deg (-1)", "9.3 deg", "10.3 deg (+1)", "11.3 deg (+2)", "12.3 deg (+3)")
    ],
}


def test_lecture_des_crans():
    opts = pitmenu.wing_options(ITEM)
    assert opts[0] == (0, 6.3, -3) and opts[3] == (3, 9.3, 0) and opts[-1] == (6, 12.3, 3)


def test_choix_du_cran():
    o = pitmenu.wing_options(ITEM)
    assert pitmenu.pick_wing(o, 3, "deg", 12) == 6  # « l'aileron à 12 » : 12,3 degrés, le plus proche
    assert pitmenu.pick_wing(o, 3, "deg", 8.5) == 2
    assert pitmenu.pick_wing(o, 3, "deg", 2) == 1  # « aileron à 2 » : pas de 2 degrés, c'est le 2e cran
    assert pitmenu.pick_wing(o, 3, "step", 1) == 4
    assert pitmenu.pick_wing(o, 3, "step", -2) == 1
    assert pitmenu.pick_wing(o, 6, "step", 1) == 6  # déjà au bout : on reste au bout
    assert pitmenu.pick_wing(o, 0, "origin", 0) == 3


def _dit(t, game="lmu"):
    i18n.set_lang("fr")
    vu = []
    q.WING_SET = lambda m, v: vu.append((m, v)) or "ok"
    s = Snapshot()
    s.connected = s.on_track = True
    s.game = game
    try:
        r = q.answer(t, s, Plan())
    finally:
        q.WING_SET = None
    return vu, r


def test_ordres_a_la_voix():
    assert _dit("L'aileron à 12.")[0] == [("deg", 12.0)]
    assert _dit("Leileron à 12.")[0] == [("deg", 12.0)]  # comme dans le journal de Papy
    assert _dit("Mets l'aileron à 9,3 degrés.")[0] == [("deg", 9.3)]
    assert _dit("Monte l'aileron d'un cran.")[0] == [("step", 1.0)]
    assert _dit("Baisse l'aileron de deux crans.")[0] == [("step", -2.0)]
    assert _dit("Remets l'aileron d'origine.")[0] == [("origin", 0.0)]
    assert _dit("More wing.")[0] == [("step", 1.0)]


def test_seulement_lmu_et_pas_les_questions():
    vu, r = _dit("Monte l'aileron d'un cran.", game="acevo")
    assert vu == [] and "Le Mans Ultimate" in r
    assert _dit("Quel est mon aileron ?")[0] == []


def test_set_wing_ecrit_le_menu(monkeypatch):
    import copy

    i18n.set_lang("fr")
    menu = [copy.deepcopy(ITEM)]
    sent = []
    monkeypatch.setattr(pitmenu, "read_menu", lambda: copy.deepcopy(sent[-1] if sent else menu))
    monkeypatch.setattr(pitmenu, "_req", lambda m, p, b=None: sent.append(copy.deepcopy(b)) or (200, None))
    monkeypatch.setattr(pitmenu.time, "sleep", lambda x: None)
    crew = pitmenu.PitCrew({}, demo=False)
    assert crew.set_wing("deg", 12) == "Aileron à 12,3 degrés au prochain arrêt."
    assert sent[-1][0]["currentSetting"] == 6
    assert "déjà" in crew.set_wing("deg", 12)
    monkeypatch.setattr(pitmenu, "read_menu", lambda: [])
    assert "Pas de réglage d'aileron" in crew.set_wing("deg", 9)
