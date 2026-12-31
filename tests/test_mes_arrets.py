"""31/12 (joueur LMU) : programmer ses arrêts à l'avance, « arrêt au tour 15 avec pneus »."""

import i18n
import mesarrets
import questions as q
from strategy import Engineer
from telemetry import Snapshot


def test_comprendre_les_phrases():
    n = q._norm
    assert mesarrets.parse(n("Arrêt au tour 15 avec pneus")) == ("add", 15, True)
    assert mesarrets.parse(n("arrêt au tour vingt-deux sans pneus")) == ("add", 22, False)
    assert mesarrets.parse(n("box au tour 30, on garde les pneus")) == ("add", 30, False)
    assert mesarrets.parse(n("arrêt au tour 8")) == ("add", 8, None)
    assert mesarrets.parse(n("efface mes arrêts")) == ("clear",)
    assert mesarrets.parse(n("quels sont mes arrêts ?")) == ("list",)
    assert mesarrets.parse(n("stop on lap 12 with tyres")) == ("add", 12, True)
    assert mesarrets.parse(n("combien de tours avant l'arrêt")) is None


def test_question_route_vers_mes_arrets(monkeypatch):
    i18n.set_lang("fr")
    ms = mesarrets.MyStops({})
    monkeypatch.setattr(q, "MY_STOPS", ms)
    s = Snapshot()
    s.on_track, s.session, s.track = True, "essais", "Spa"
    assert "arrêt au tour 15, avec 4 pneus neufs" in q.answer("arrêt au tour 15 avec pneus", s, None)
    assert "arrêt au tour 32, on garde les pneus" in q.answer("arrêt au tour 32 sans pneus", s, None)
    assert q.answer("quels sont mes arrêts", s, None) == "2 arrêts programmés : tour 15 avec pneus, tour 32 sans pneus."
    assert "effacé" in q.answer("efface mes arrêts", s, None)
    assert ms.stops == []


def test_oublie_au_changement_de_circuit():
    ms = mesarrets.MyStops({})
    ms.add(15, True, "Spa")
    assert ms.next_stop(3, "Spa")[0]["lap"] == 15
    assert ms.next_stop(3, "Monza") == (None, None)


def _run(e, laps_done, fuel, fpl=2.0, total_laps=40):
    s = Snapshot()
    s.on_track, s.session, s.game_phase, s.track = True, "course", 5, "Spa"
    s.fuel, s.fuel_capacity, s.laps_done, s.lap_frac = fuel, 75.0, laps_done, 0.1
    s.time_left = (total_laps - laps_done) * 100.0
    s.last_lap = s.best_lap = 100.0
    s.elapsed = 500.0 + laps_done * 100.0
    e._per_lap = lambda attr, safe=False: fpl if attr == "fuel" else None
    e._avg_lap = lambda: 100.0
    return e.update(s)


def test_la_strategie_suit_le_plan():
    i18n.set_lang("fr")
    e = Engineer()
    said = []
    e.on_say = lambda t, u: said.append(t)
    e.my_stops = mesarrets.MyStops({})
    e.my_stops.add(15, True, "Spa")
    p = _run(e, 5, 60.0)  # 60 L à 2 L/tour : autonomie 30 tours, mais le pilote veut s'arrêter au tour 15
    assert p.box_lap == 15 and p.laps_until_box == 10
    assert p.change_tyres is True
    assert p.stops_needed >= 1


def test_plan_impossible_avec_la_conso():
    i18n.set_lang("fr")
    e = Engineer()
    said = []
    e.on_say = lambda t, u: said.append(t)
    e.my_stops = mesarrets.MyStops({})
    e.my_stops.add(30, None, "Spa")
    p = _run(e, 5, 20.0)  # 20 L : 10 tours d'autonomie, le tour 30 est hors de portée
    assert p.box_lap < 30
    assert any("tu n'arriveras pas au tour 30" in t for t in said)


def test_arret_pour_les_pneus_meme_si_l_essence_suffit():
    i18n.set_lang("fr")
    e = Engineer()
    e.on_say = lambda t, u: None
    e.my_stops = mesarrets.MyStops({})
    e.my_stops.add(20, True, "Spa")
    p = _run(e, 5, 75.0, fpl=1.5, total_laps=40)  # 75 L à 1,5 L/tour : assez pour finir, arrêt voulu pour les pneus
    assert p.box_lap == 20 and p.change_tyres is True and p.stops_needed == 1


def test_pneus_du_plan_a_l_entree_des_stands():
    i18n.set_lang("fr")
    e = Engineer()
    e.on_say = lambda t, u: None
    e.my_stops = mesarrets.MyStops({})
    e.my_stops.add(15, False, "Spa")
    s = Snapshot()
    s.on_track, s.session, s.track, s.in_pits = True, "course", "Spa", True
    s.fuel, s.fuel_capacity, s.laps_done = 20.0, 75.0, 14
    from strategy import Plan

    p = Plan()
    p.laps_to_finish = 20
    e._per_lap = lambda attr, safe=False: 2.0 if attr == "fuel" else None
    e._pit_now(s, p, 2.0, None)
    assert p.change_tyres is False and p.pit_now
