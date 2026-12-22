"""Mode découverte (document validé par Laurent le 18/12)."""

import i18n
from decouverte import GAP_FAST, GAP_TRACK, Decouverte
from telemetry import Snapshot


def _d(tmp_path, new=True):
    i18n.set_lang("fr")
    return Decouverte(tmp_path / "decouverte.json", new_install=new)


def _garage():
    s = Snapshot()
    s.connected = True
    return s


def _track(laps=0, session="essais"):
    s = Snapshot()
    s.connected = s.on_track = True
    s.track, s.session, s.laps_done, s.speed, s.game_phase = "Spa", session, laps, 50.0, 5
    return s


def test_nouvelle_installation_commence_au_garage(tmp_path):
    d = _d(tmp_path)
    t = d.tick(_garage(), now=1000)
    assert "radio check" in t
    # on attend le radio check avant l'étape 2
    assert d.tick(_garage(), now=1000 + GAP_FAST + 1) is None
    reply, prefix = d.heard("radio check", now=1010)
    assert reply is None and prefix.startswith("Parfait")
    assert "météo" in d.tick(_garage(), now=1020)


def test_jamais_quand_la_radio_parle(tmp_path):
    d = _d(tmp_path)
    assert d.tick(_garage(), now=1000, quiet=False) is None


def test_pas_de_redite(tmp_path):
    d = _d(tmp_path)
    d.heard("combien d'essence", now=5)  # déjà utilisé : l'étape 5 saute
    d.done |= {1, 2, 3, 4}
    s = _track(laps=2)
    s.tyre_temp = [40.0] * 4
    assert d.tick(s, now=1000) is None
    s.tyre_temp = [80.0] * 4
    assert "pneus" in d.tick(s, now=2000)
    assert d.tick(s, now=2000 + GAP_TRACK - 1) is None  # une étape au plus toutes les 3 minutes


def test_en_course_seulement_au_calme(tmp_path):
    d = _d(tmp_path)
    d.done |= set(range(1, 12))
    s = _track(laps=4, session="course")
    s.gap_class_ahead = 0.8
    assert d.tick(s, now=1000) is None  # bataille
    s.gap_class_ahead = 4.0
    assert "écart" in d.tick(s, now=1000)


def test_joueur_actuel_on_propose_une_fois(tmp_path):
    d = _d(tmp_path, new=False)
    assert not d.on
    assert "nouveautés" in d.tick(_garage(), now=100)
    reply, _ = d.heard("oui", now=110)
    assert d.on and "parti" in reply
    d2 = Decouverte(tmp_path / "decouverte.json")
    assert d2.on and d2.offer == "done"  # gardé, et plus jamais reproposé


def test_commandes_du_tuto(tmp_path):
    d = _d(tmp_path)
    assert "plus rien" in d.heard("arrête le tuto")[0] and not d.on
    assert d.heard("reprends le tuto")[0] and d.on
    d.done.add(1)
    assert "radio check" in d.heard("recommence le tuto")[0] or not d.done
    assert d.done == set()
    r, _ = d.heard("qu'est-ce que tu sais faire ?")
    assert "radio check" in r


def test_pages_et_seances(tmp_path):
    d = _d(tmp_path)
    d.page("debrief")
    assert 15 in d.done
    s = _track(laps=3)
    d.tick(s, now=0)
    d.tick(_garage(), now=1)  # retour au garage après 3 tours : une séance de plus
    assert d.sessions == 1
    assert d.info()["done"] == 1 and d.info()["total"] == 20


def test_proposition_sans_reponse_reposee_une_fois(tmp_path):
    d = _d(tmp_path, new=False)
    assert "nouveautés" in d.tick(_garage(), now=100)
    assert d.tick(_garage(), now=100 + 61) is None  # pas de réponse : on n'insiste pas tout de suite
    assert d.tick(_garage(), now=300) is None
    assert "nouveautés" in d.tick(_garage(), now=800)  # reposée une fois, plus tard
    d.tick(_garage(), now=900)
    assert d.offer == "done"
