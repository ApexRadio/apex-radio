"""Tuto (mode découverte), version du 22/12 : fenêtre au lancement, course de 5 minutes, rien d'autre que le tuto."""

import i18n
from decouverte import GAP, TRY_WINDOW, WARMUP_GREEN, Decouverte
from telemetry import Snapshot


def _d(tmp_path):
    i18n.set_lang("fr")
    return Decouverte(tmp_path / "decouverte.json")


def _garage():
    s = Snapshot()
    s.connected = True
    return s


def _track(laps=1, session="course"):
    s = Snapshot()
    s.connected = s.on_track = True
    s.track, s.session, s.laps_done, s.speed, s.game_phase = "Spa", session, laps, 150.0, 5
    s.best_lap = 120.0
    return s


def test_fenetre_au_lancement_puis_plus_tard(tmp_path):
    d = _d(tmp_path)
    assert d.info()["ask"] and not d.on
    assert d.tick(_garage(), now=100) is None  # sans réponse, l'ingé ne dit rien
    d.later()
    d2 = Decouverte(tmp_path / "decouverte.json")
    assert not d2.info()["ask"] and not d2.on  # plus redemandé : il est dans les Réglages


def test_tuto_en_entier(tmp_path):
    d = _d(tmp_path)
    d.start(now=0)
    assert "course de 5 minutes" in d.tick(_garage(), now=1)
    t = d.tick(_garage(), now=1 + GAP)
    assert "radio check" in t and d.info()["step"] == 1
    assert "dis la phrase" in d.info()["hint"]
    reply, prefix = d.heard("radio check", now=12)
    assert reply is None and prefix  # félicité
    assert "météo" in d.tick(_garage(), now=12 + GAP)
    # pas essayé : on passe à la suite après 30 s
    assert d.tick(_garage(), now=20 + TRY_WINDOW - 5) is None
    assert d.tick(_garage(), now=20 + TRY_WINDOW + 1) is None
    assert "silence" in d.tick(_garage(), now=20 + TRY_WINDOW + GAP)
    now = 100.0
    for _ in range(3):
        now += GAP
        d.tick(_garage(), now=now)
    # les étapes de piste attendent la piste
    assert d.tick(_garage(), now=now + 60) is None
    assert "week-end de course" in d.info()["hint"]
    s = _track()
    now += 100
    assert d.tick(s, now=now) is None  # juste après le départ : on laisse piloter
    now += WARMUP_GREEN + 1
    said = []
    for _ in range(40):
        now += TRY_WINDOW + GAP
        x = d.tick(s, now=now)
        if x:
            said.append(x)
    assert len(said) == 10 and "essence" in said[0]
    assert "reviens au garage" in d.info()["hint"]
    for _ in range(20):
        now += TRY_WINDOW + GAP
        x = d.tick(_garage(), now=now)
        if x:
            said.append(x)
    assert "Fin du tuto" in said[-1] and not d.on
    assert d.info()["passed"] == 20


def test_pas_de_redite_et_atelier_seulement_lmu(tmp_path):
    d = _d(tmp_path)
    d.heard("combien d'essence", now=5)  # déjà utilisé : l'étape 5 saute
    d.start(now=0)
    d.shown |= {1, 2, 3, 4}
    d.tick(_garage(), now=1)
    s = _track()
    d.tick(s, now=10)
    assert "pneus" in d.tick(s, now=10 + WARMUP_GREEN + GAP)
    d.shown |= set(range(5, 17))
    g = _garage()
    g.game = "acevo"
    d.tick(g, now=500)  # l'étape des pneus n'a pas été essayée : on passe
    assert "par-dessus" in d.tick(g, now=500 + GAP)  # étape 17 (atelier setup) sautée hors LMU


def test_jamais_quand_la_radio_parle(tmp_path):
    d = _d(tmp_path)
    d.start(now=0)
    assert d.tick(_garage(), now=100, quiet=False) is None


def test_commandes_du_tuto(tmp_path):
    d = _d(tmp_path)
    r, _ = d.heard("qu'est-ce que tu sais faire ?")
    assert "lance le tuto" in r
    assert d.heard("lance le tuto")[0] and d.on
    assert "Réglages" in d.heard("arrête le tuto")[0] and not d.on
    d.done.add(1)
    d.heard("recommence le tuto")
    assert d.on and d.done == set()


def test_pages(tmp_path):
    d = _d(tmp_path)
    d.page("debrief")
    assert 15 in d.done and d.info()["done"] == 1 and d.info()["total"] == 20
