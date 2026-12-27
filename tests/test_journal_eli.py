"""Journal d'un joueur (27/12, LMU, BMW M4 GT3 au Paul Ricard, course multiclasse d'une heure)."""

from types import SimpleNamespace as V

import telemetry


def _v(tbl, lbl, laps, dist):
    return V(mTimeBehindLeader=tbl, mLapsBehindLeader=lbl, mTotalLaps=laps, mLapDist=dist)


def test_ecart_juste_quand_le_leader_double_une_seule_des_deux_voitures():
    lap, L = 130.0, 5800.0
    moi = _v(40.0, 0, 9, 2900.0)  # même tour que le leader général
    p2 = _v(47.0 - 130.0, 1, 9, 2900.0 - 7 / 130 * L)  # doublé par le leader : l'écart au leader repart de zéro
    g = telemetry.lmu_gap(moi, p2, lap, L)
    assert g is not None and abs(g - 7.0) < 0.5  # avant : rien (« il me faut un tour complet »)
    p2b = _v(47.0 + 130.0, 0, 9, 2900.0 - 7 / 130 * L)  # l'autre sens : avant « 137 secondes »
    assert abs(telemetry.lmu_gap(moi, p2b, lap, L) - 7.0) < 0.5
    normal = _v(47.0, 0, 9, 2900.0 - 7 / 130 * L)
    assert abs(telemetry.lmu_gap(moi, normal, lap, L) - 7.0) < 1e-6  # cas normal : la formule du jeu, précise
    tour = _v(40.0 + 3.0, 1, 8, 2900.0 - 3 / 130 * L)  # un tour et 3 s derrière : vraiment un tour d'écart
    assert abs(telemetry.lmu_gap(moi, tour, lap, L) - 133.0) < 1.0


def test_energie_5_pourcent(monkeypatch):
    import i18n
    import questions as q
    from strategy import Plan
    from telemetry import Snapshot

    i18n.set_lang("fr")
    vu = []
    monkeypatch.setattr(q, "AMOUNT_SET", lambda l, e: vu.append(e) or True)
    s = Snapshot()
    s.on_track, s.session, s.energy, s.fuel_capacity = True, "course", 0.5, 100.0
    r = q.answer("Règle le stand avec 5% d'énergie.", s, Plan())
    assert not vu and "déjà 50 %" in r and "rajoute 5 %" in r
    r = q.answer("Rajoute 5% d'énergie.", s, Plan())
    assert vu and abs(vu[-1] - 0.55) < 1e-6 and "55 %" in r
    vu.clear()
    q.answer("Mets l'énergie à 100 %.", s, Plan())
    assert vu == [1.0]


def test_questions_mal_comprises():
    import i18n
    import questions as q
    from strategy import Plan
    from telemetry import Snapshot

    i18n.set_lang("fr")
    s = Snapshot()
    s.on_track, s.session, s.time_left, s.last_lap, s.track_temp, s.air_temp = True, "course", 480, 130.0, 40.0, 25.0
    assert "piste 40" in q.answer("Temperature de pistes.", s, Plan())  # avant : les températures des pneus
    assert "8 minutes" in q.answer("Combien de temps de course ?", s, Plan())
    assert "pas compris" not in q.answer("Où sont mes concurrents ?", s, Plan()).lower()
    assert "pas encore de temps" not in q.answer("Quelle est ma régularité ?", s, Plan())


def test_briefing_arret_au_dernier_tour():
    import i18n
    import tactics
    from telemetry import Snapshot

    i18n.set_lang("fr")
    t = tactics.FuelBook.__new__(tactics.FuelBook)
    s = Snapshot()
    s.session, s.time_left, s.max_laps, s.game_phase = "course", 120.0, None, 3
    t.need = lambda s: {"laps": 28, "stop": True, "litres": 96, "cap": 95.0, "energy": None}
    t._mine = lambda s: {"race_min": 60, "fpl": 3.4, "avg": 130.0}
    t._stops = lambda s, n: (1, 28)
    t.weather = None
    out = t.briefing(s)
    assert "vers le tour 28" not in out and "sans s'arrêter" in out


def test_reservoir_jamais_plus_petit_que_l_essence_vue():
    seen = {}
    assert telemetry.tank_capacity(seen, "Peugeot", 107.0, 70.0) == 107.0  # 27/12 : 2 arrêts au lieu d'un
    assert telemetry.tank_capacity(seen, "Peugeot", 33.0, 70.0) == 107.0  # même en fin de relais
    assert telemetry.tank_capacity(seen, "BMW", 50.0, 100.0) == 100.0  # cas normal


def test_pas_de_conseil_sur_un_reglage_na():
    import setups

    class S:
        vehicle = "Peugeot 9X8"

        def get(self, sec, key):
            return (0, "N/A", "")

    ws = setups.Workshop.__new__(setups.Workshop)
    ws.catalog = {}
    assert ws._step(S(), "REARWING", "RWSetting", 1) is None


def test_c_est_full(monkeypatch):
    import i18n
    import questions as q
    from strategy import Plan
    from telemetry import Snapshot

    i18n.set_lang("fr")
    s = Snapshot()
    s.on_track, s.session, s.energy, s.fuel_capacity, s.fuel = True, "course", 0.3, 110.0, 33.0
    vu = []
    monkeypatch.setattr(q, "AMOUNT_SET", lambda l, e: vu.append(e) or True)
    assert "plein" in q.answer("100% ? Non, c'est full.", s, Plan()) and vu == [1.0]


def test_au_stand_on_met_ce_qui_a_ete_annonce():
    from types import SimpleNamespace as NS

    import strategy

    annonce = strategy.Plan()
    annonce.ready, annonce.energy_target, annonce.fuel_total = True, 1.0, 70.0
    eng = NS(_per_lap=lambda attr, safe=False: 0.022 if attr == "energy" else 2.5, relay_tyres=False, plan=annonce)
    s = NS(fuel=33.0, fuel_capacity=110.0, energy=0.30)
    p = strategy.Plan()
    p.laps_to_finish = 28.0
    strategy.Engineer._pit_now(eng, s, p, 2.5, 0.022)
    assert p.energy_target == 1.0  # « box box, énergie à 100 % » : pas 97 % au menu (27/12)


def test_journal_27_12_seiya(monkeypatch):
    """Même course de 90 min à Monza, autre split : arrêt, roue perdue, voiture « Custom Team »."""
    import alerts
    import i18n
    import questions as q
    from strategy import Plan
    from telemetry import Snapshot

    i18n.set_lang("fr")
    s = Snapshot()
    s.on_track, s.session, s.game = True, "course", "acevo"
    r = q.answer("Combien de temps va me coûter l'arrêt ?", s, Plan())
    assert "temps perdu au stand" in r and "tour" not in r.split(":")[0]  # avant : « tu rentres à la fin du tour 47 »
    d = alerts.Damage()
    dit = []
    d._check = (0.0, None)
    d._big_hit = __import__("time").monotonic()
    d.wear = {"aero": 0.0, "susp": [0, 0, 0, 0]}
    d._last_fetch, d._fetching = 1.0, False
    d._verdict(lambda _k, m, **kw: dit.append(m))
    assert not dit  # pas de « Contact, pas de dégâts » juste après « Roue avant droite perdue ! »
