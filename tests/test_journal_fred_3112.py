"""31/12 (journal de Fred, Oreca au Mans) : garde au sol à la voix, TC + TC Slip annoncés deux fois,
drapeau bleu juste après « Hypercar dans tes roues »."""

import re
from types import SimpleNamespace as NS

import behavior
import i18n
import questions as q
import sobriete
import strategy
from behavior import Behavior
from strategy import Engineer


def _topic(t):
    n = q._norm(t)
    return next((f.__name__ for r, f in q.TOPICS if re.search(r, n)), None)


def test_questions_garde_au_sol_reconnues():
    for t in (
        "Est-ce que la voiture frotte de l'avant ou de l'arrière ?",
        "La voiture est trop basse de devant ou à l'arrière ?",
        "Ma voiture est trop basse.",
        "La voiture frotte le sol.",
        "Is the car bottoming out?",
    ):
        assert _topic(t) == "ride_height", t
    assert _topic("quelle est ma pression trop basse") != "ride_height"
    assert _topic("écart avec la voiture devant") == "gaps"


def _beh(rmin, findings=()):
    return NS(susp=NS(history=[{"rmin": rmin}] * 3, findings=list(findings)))


def test_reponse_garde_au_sol(monkeypatch):
    i18n.set_lang("fr")
    monkeypatch.setattr(q, "BEHAVIOR", _beh([0.011, 0.014], [("packer_less", "F"), ("packer_less", "R")]))
    r = q.ride_height(None, None)
    assert "ne touche pas" in r and "11 millimètres" in r and "butées" in r
    monkeypatch.setattr(q, "BEHAVIOR", _beh([0.0, 0.02]))
    assert "touche le sol à l'avant" in q.ride_height(None, None)
    monkeypatch.setattr(q, "BEHAVIOR", NS(susp=NS(history=[], findings=[])))
    assert "pas encore" in q.ride_height(None, None)


def _ctrl_run(monkeypatch, seq):
    clock = [100.0]
    monkeypatch.setattr(behavior.time, "monotonic", lambda: clock[0])
    b = Behavior.__new__(Behavior)
    b.map = NS(track="Le Mans")
    b.ctrl, b.ctrl_pending, b.ctrl_track = {"tc": 4, "tcslip": 4, "tccut": 6}, {}, "Le Mans"
    b.laps_seen, b.history, b.repeats, b.group_said, b.issues = 0, [], {}, {}, []
    said = []
    b.say = lambda _k, m: said.append(m)
    for m in seq:
        for _ in range(4):
            clock[0] += 1.0
            b._controls({"speed": 60, **m})
    return said


def test_tc_et_tc_slip_ensemble_une_seule_annonce(monkeypatch):
    i18n.set_lang("fr")
    said = _ctrl_run(monkeypatch, [{"tc": 5, "tcslip": 5, "tccut": 6}])
    assert len(said) == 1 and "5" in said[0]


def test_tc_seul_toujours_annonce(monkeypatch):
    i18n.set_lang("fr")
    said = _ctrl_run(monkeypatch, [{"tc": 5, "tcslip": 4, "tccut": 6}])
    assert len(said) == 1


def _blue(monkeypatch, traffic_ago):
    clock = [5000.0]
    monkeypatch.setattr(strategy.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(sobriete, "TRAFFIC_BEHIND", [clock[0] - traffic_ago])
    e = Engineer.__new__(Engineer)
    e._was_yellow, e._was_blue = False, False
    said = []
    e.say = lambda _k, m, **kw: said.append(m)
    s = NS(yellow=False, blue=True, on_track=True, in_pits=False, done=False, elapsed=600.0, session="essais")
    e._flags(s)
    return said


def test_bleu_pas_redit_juste_apres_le_trafic(monkeypatch):
    i18n.set_lang("fr")
    assert not any("leu" in m for m in _blue(monkeypatch, 10))
    assert any("leu" in m for m in _blue(monkeypatch, 120))


def test_dans_tes_roues_seulement_quand_elle_est_la():
    """31/12 (Laurent) : « Hypercar dans tes roues » alors qu'elle était encore loin (ligne droite du Mans)."""
    from alerts import Traffic

    i18n.set_lang("fr")
    t = Traffic()
    said = []
    me = {"me": True, "c": "LMP2", "cls": "LMP2", "f": 0.5, "laps": 10}
    pace = {"HY": 212.0, "LMP2": 230.0}
    now = 1000.0
    # Le Mans (13,6 km), ta vitesse moyenne 59 m/s : 130 m puis 100 m derrière = « moins de 2 s » à l'ancienne
    for dm in (300, 130, 100, 80):
        hy = {"id": 7, "c": "HY", "cls": "Hypercar", "f": 0.5 - dm / 13600}
        t._faster_behind(NS(track_len=13600.0, cars=[me, hy]), me, pace, 230.0, 59.0, now, lambda _k, m, **kw: said.append(m))
        now += 3
    assert not any("roues" in m for m in said), said
    hy = {"id": 7, "c": "HY", "cls": "Hypercar", "f": 0.5 - 40 / 13600}
    t._faster_behind(NS(track_len=13600.0, cars=[me, hy]), me, pace, 230.0, 59.0, now + 40, lambda _k, m, **kw: said.append(m))
    assert any("roues" in m for m in said), said


def test_voix_legeres_marquees():
    """31/12 (Kinou) : Estelle (Pocket) fait perdre des images/s, Siwis (Piper) presque pas."""
    import voice

    cat = {v["id"]: v for v in voice.catalog("fr")}
    assert cat["siwis"]["light"] is True
    assert cat["estelle"]["light"] is False and cat["paul"]["light"] is False


def test_journal_lignes_entieres():
    """31/12 : deux fils qui écrivent en même temps ne mélangent plus leurs lignes dans journal.txt."""
    import io
    import threading

    import app

    f = io.StringIO()
    tee = app._Tee(io.StringIO(), f)
    tee.write("  Suspension tour 1 : sol mini")
    t = threading.Thread(target=lambda: (tee.write("  [radio] Côté pneus"), tee.write("\n")))
    t.start()
    t.join()
    tee.write(" 10 mm")
    tee.write("\n")
    assert f.getvalue().splitlines() == ["  [radio] Côté pneus", "  Suspension tour 1 : sol mini 10 mm"]


def test_voix_pocket_gardee_sur_le_disque(tmp_path, monkeypatch):
    """31/12 (Kinou) : une phrase déjà dite par Estelle n'est pas recalculée (pas de processeur pris au jeu)."""
    import voice

    monkeypatch.setattr(voice, "VOICE_CACHE", tmp_path)
    calls = []

    def make():
        calls.append(1)
        return b"\x01\x02" * 100

    a = voice.pocket_cached(("fr", "estelle"), 1.0, "Hypercar dans tes roues.", make)
    b = voice.pocket_cached(("fr", "estelle"), 1.0, "Hypercar dans tes roues.", make)
    assert a == b and len(calls) == 1
    voice.pocket_cached(("fr", "paul"), 1.0, "Hypercar dans tes roues.", make)  # autre voix : autre son
    assert len(calls) == 2
    monkeypatch.setattr(voice, "VOICE_CACHE_MAX", 1)
    voice._prune_cache()
    assert len(list(tmp_path.glob("*.pcm"))) == 1


def test_phrases_preparees_existent_vraiment():
    """Les phrases calculées d'avance pour Estelle / Paul sont bien celles que dit alerts.py (sinon : calcul pour rien)."""
    import inspect

    import alerts
    import voice

    src = inspect.getsource(alerts)
    for t in voice.WARM_POCKET:
        if "dans tes roues" in t:
            assert '{name} dans tes roues, garde ta ligne.' in src
        elif "qui arrive derrière" in t:
            assert '{name} qui arrive derrière, {secs} secondes.' in src
        elif t.startswith("Attention en sortie"):
            assert "Attention en sortie, {name} qui arrive, reste sur ta ligne." in src
        else:
            assert t in src, t


def test_annonces_de_tour_courtes():
    """31/12 (Laurent) : en passant la ligne, l'essentiel seulement : un seul secteur, pas les trois."""
    import laptimes

    i18n.set_lang("fr")
    lt = laptimes.LapTimes.__new__(laptimes.LapTimes)
    t = lt._pb_text(141.15, 141.55, [-0.6, 0.4, -0.2])
    assert t == "Nouveau record perso ici ! 2 minute 21,15, tu gagnes 4 dixièmes, surtout au secteur 1."
    assert laptimes.slower_than_best(0.9, laptimes.key_sector([0.0, 0.7, 0.3], gained=False)) == (
        "9 dixièmes plus lent que ton record, surtout au secteur 2."
    )
    assert laptimes.key_sector([0.05, 0.02, 0.0], gained=False) is None
    one = lt._one([0.3, -0.2, 0.0], "la voiture devant")
    assert one == "Sur la voiture devant, tu perds 1 dixième au tour, surtout au secteur 1."
    assert lt._one([-0.02, 0.01, 0.0], "la voiture devant") == "Même rythme que la voiture devant."


def test_tchat_twitch_nom_de_chaine():
    """31/12 (suggestion d'un joueur) : tchat Twitch en overlay ; le nom de la chaîne est nettoyé."""
    import overlays

    assert overlays.twitch_channel("https://www.twitch.tv/LoloTuner") == "lolotuner"
    assert overlays.twitch_channel("#lolotuner") == "lolotuner"
    assert overlays.twitch_channel("twitch.tv/lolo_tuner/videos") == "lolo_tuner"
    assert overlays.twitch_channel("pas un nom !") == ""
    c = overlays.clean({"tchat": True, "twitch": "LoloTuner"})
    assert c["tchat"] is True and c["twitch"] == "lolotuner"
    assert "tchat" in overlays.BLOCKS


def test_overlay_drapeaux_et_ecarts():
    """31/12 : deux nouveaux overlays : le drapeau en cours, et les écarts devant / derrière avec la tendance."""
    import overlays

    s = NS(on_track=True, penalties=0, meatball=False, yellow=False, yellow_sectors=[2], blue=True, pen_warning=False, lap_invalid=False)
    assert overlays.flags(s)["fr"] == "JAUNE SECTEUR 2"  # le jaune passe avant le bleu
    s.yellow_sectors = []
    assert overlays.flags(s)["k"] == "blue"
    s.blue = False
    assert overlays.flags(s) is None  # tout va bien : bloc caché
    s.penalties = 1
    assert overlays.flags(s)["fr"] == "PÉNALITÉ À PURGER"
    overlays._GAP_HIST.clear()
    car = NS(ahead={"name": "Fred", "cpos": 4}, behind=None, gap_class_ahead=3.0, gap_class_behind=None, laps_done=5)
    assert overlays.gaps(car)["ahead"]["trend"] is None
    for lap, g in ((6, 2.7), (7, 2.4)):
        car.laps_done, car.gap_class_ahead = lap, g
        r = overlays.gaps(car)
    assert r["ahead"]["gap"] == 2.4 and r["ahead"]["trend"] == -0.3 and r["behind"] is None


def test_rf2_sonde_du_menu_des_stands_en_lecture(monkeypatch):
    """31/12 : la sonde rF2 ne fait que lire (GET), et dit dans le journal ce qu'elle a trouvé."""
    import io
    import json
    import urllib.request

    import rf2

    seen, lines = [], []

    class Op:
        def open(self, req, timeout=3):
            seen.append((req.get_method(), req.full_url))
            if ":5397/" in req.full_url:
                raise OSError("refusé")
            return io.BytesIO(json.dumps([{"name": "FUEL:"}, {"name": "TIRES:"}]).encode())

    monkeypatch.setattr(urllib.request, "build_opener", lambda *a: Op())
    assert rf2.probe_rest(lines.append) == 6397
    assert all(m == "GET" for m, _ in seen)
    assert "illisible" in lines[0] and "['FUEL:', 'TIRES:']" in lines[1]


def test_acc_essence_de_l_ecran_des_stands():
    """31/12 : ACC ne se règle pas par Apex, mais l'ingé prévient si l'essence de l'écran des stands est fausse."""
    from strategy import Plan

    i18n.set_lang("fr")
    e = Engineer.__new__(Engineer)
    said = []
    e.say = lambda k, t, **kw: said.append(t)
    s = NS(game="acc", mfd_fuel=20.0, pit_stops=0, in_pits=False)
    p = Plan()
    p.fuel_to_add, p.stops_needed, p.laps_until_box = 34.4, 1, 1
    e._acc_mfd(s, p, 100.0)
    e._acc_mfd(s, p, 101.0)  # une seule fois par arrêt
    assert said == ["Sur ton écran des stands, l'essence est à 20 litres : il en faut 34. Corrige-la avant de rentrer."]
    said.clear()
    s.pit_stops, s.mfd_fuel = 1, 33.0  # à 2 litres près : rien à dire
    e._acc_mfd(s, p, 200.0)
    assert said == []


def test_tchat_social_stream_ninja():
    """31/12 : YouTube, TikTok… par Social Stream Ninja : l'identifiant de session (ou un de ses liens) est nettoyé."""
    import overlays

    assert overlays.ssn_session("https://socialstream.ninja/dock.html?session=AbC123xyz&password=no") == "AbC123xyz"
    assert overlays.ssn_session("AbC123xyz") == "AbC123xyz"
    assert overlays.ssn_session("<script>") == ""
    assert overlays.clean({"ssn": "AbC123xyz"})["ssn"] == "AbC123xyz"


def test_setup_qualif_lu_dans_lmu(tmp_path):
    """01/01 : l'avertissement « setup qualif chargé » se fie au setup chargé dans LMU, pas à l'historique du mode."""
    import setups

    w = setups.Workshop.__new__(setups.Workshop)
    w._last_active = "Qatar\\APEX Oreca 07 Qatar ELMS Course"
    assert w.loaded_name("Qatar") == "APEX Oreca 07 Qatar ELMS Course"
    assert "qualif" not in w.loaded_name("Qatar").lower()


def test_arret_garde_l_energie_annoncee():
    """01/01 (joueur, Le Mans) : « box, énergie à 63 % » puis 55 % à l'entrée des stands. Le minimum annoncé reste."""
    import strategy

    eng = strategy.Engineer.__new__(strategy.Engineer)
    eng._per_lap = lambda attr, safe=False: 7.7 if attr == "fuel" else 0.097
    eng.relay_tyres = False
    s = NS(fuel=20.0, fuel_capacity=110.0, energy=0.18, pit_stops=1)
    box = strategy.Plan()
    box.ready, box.laps_until_box, box.stops_needed, box.fuel_total, box.energy_target = True, 0, 1, 66.0, 0.63
    eng._note_announced(s, box)
    eng.plan = strategy.Plan()
    eng.plan.ready, eng.plan.pit_now = True, True  # déjà un plan « arrêt maintenant » : l'ancien code oubliait le 63 %
    p = strategy.Plan()
    p.laps_to_finish = 4.5
    strategy.Engineer._pit_now(eng, s, p, 7.7, 0.097)
    assert p.energy_target >= 0.63 and p.fuel_total >= 66.0
    s.pit_stops = 2  # arrêt suivant : l'ancien minimum ne compte plus
    p = strategy.Plan()
    p.laps_to_finish = 4.5
    strategy.Engineer._pit_now(eng, s, p, 7.7, 0.097)
    assert p.energy_target < 0.63


def test_dans_tes_roues_une_fois_par_voiture_qui_te_prend_un_tour():
    """01/01 : « Il est dans tes roues, laisse-le passer » 29 fois pour des voitures qui avaient déjà pris un tour."""
    from alerts import Traffic

    i18n.set_lang("fr")
    t = Traffic()
    said = []
    me = {"me": True, "c": "HY", "cls": "Hypercar", "f": 0.5, "laps": 10}
    pace = {"HY": 200.0}
    now = 1000.0
    for _ in range(6):  # la même voiture, un tour devant, repasse sous les 60 m toutes les 3 minutes
        for dm in (200, 100, 50, 30):
            c = {"id": 3, "c": "HY", "cls": "Hypercar", "f": 0.5 - dm / 13600, "laps": 11}
            t._faster_behind(
                NS(track_len=13600.0, cars=[me, c], session="course"), me, pace, 200.0, 68.0, now, lambda _k, m, **kw: said.append(m)
            )
            now += 3
        now += 180
    assert sum("roues" in m for m in said) == 1, said


def test_te_taire_comme_silence():
    """01/01 : « Je t'invite à te taire » donnait « Pas compris »."""
    import questions
    from telemetry import Snapshot

    i18n.set_lang("fr")
    r = questions.answer("Je t'invite à te taire.", Snapshot(), __import__("strategy").Plan())
    assert "urgent" in r, r
