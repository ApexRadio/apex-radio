"""01/01/2027 : meilleur tour en course, coéquipier et rivaux (demande d'un joueur d'Automobilista 2)."""

from types import SimpleNamespace as NS

import annonces
import i18n
import pilotes
import suivi


def _mem(tmp_path, notes):
    m = pilotes.Memoire(tmp_path / "p.json")
    for nom, note in notes.items():
        m.set(nom, note)
    return m


def _snap(rivals, laps=5, best=None, session="course"):
    return NS(
        track="Spa", session=session, session_id=1, done=False, on_track=True, in_pits=False, laps_done=laps, best_lap=best, rivals=rivals
    )


def _car(name, cpos, best=None, pits=False, gap=2.0):
    return {"name": name, "cpos": cpos, "best": best, "in_pits": pits, "gap": gap}


def test_meilleur_tour_coupe_par_defaut(tmp_path):
    i18n.set_lang("fr")
    annonces.load(None)
    assert annonces.get("meilleur_tour") is False
    sv, said = suivi.Suivi(_mem(tmp_path, {})), []
    sv.update(_snap([_car("Jean Dupont", 1, 100.0)]), lambda k, m, **kw: said.append(m), now=0)
    sv.update(_snap([_car("Jean Dupont", 1, 99.0)]), lambda k, m, **kw: said.append(m), now=200)
    assert said == []


def test_meilleur_tour_annonce_avec_le_nom(tmp_path):
    i18n.set_lang("fr")
    annonces.load({"meilleur_tour": True})
    try:
        sv, said = suivi.Suivi(_mem(tmp_path, {})), []
        say = lambda k, m, **kw: said.append((k, m))  # noqa: E731
        sv.update(_snap([_car("Jean Dupont", 1, 106.5)]), say, now=0)  # premier relevé : rien
        sv.update(_snap([_car("Jean Dupont", 1, 106.5), _car("Paul Martin", 2, 106.2)]), say, now=10)
        assert len(said) == 1 and "Martin" in said[0][1] and "1 minute 46,2" in said[0][1] and said[0][0] is None
        sv.update(_snap([_car("Paul Martin", 2, 106.0)]), say, now=60)  # moins de 2 min après : pas redit
        assert len(said) == 1
        sv.update(_snap([_car("Paul Martin", 2, 106.0)], best=105.8), say, now=300)
        assert "pour toi" in said[-1][1]
        sv2, said2 = suivi.Suivi(_mem(tmp_path, {})), []
        sv2.update(_snap([_car("A B", 1, 110.0)], laps=1), lambda k, m, **kw: said2.append(m), now=0)
        sv2.update(_snap([_car("A B", 1, 109.0)], laps=1), lambda k, m, **kw: said2.append(m), now=10)
        assert said2 == []  # pas avant le 2e tour
    finally:
        annonces.load(None)


def test_coequipier_au_stand_et_places(tmp_path):
    i18n.set_lang("fr")
    sv, said = suivi.Suivi(_mem(tmp_path, {"Jean Dupont": "coequipier", "Paul Martin": "rival"})), []
    say = lambda k, m, **kw: said.append(m)  # noqa: E731
    sv.update(_snap([_car("Jean Dupont", 3), _car("Paul Martin", 5)]), say, now=0)
    sv.update(_snap([_car("Jean Dupont", 3, pits=True), _car("Paul Martin", 5)]), say, now=5)
    assert said == ["Ton coéquipier Dupont rentre au stand."]
    sv.update(_snap([_car("Jean Dupont", 3), _car("Paul Martin", 4)]), say, now=10)
    sv.update(_snap([_car("Jean Dupont", 3), _car("Paul Martin", 4)]), say, now=15)
    assert len(said) == 1  # place pas encore stable
    sv.update(_snap([_car("Jean Dupont", 3), _car("Paul Martin", 4)]), say, now=19)
    assert said[-1] == "Martin, ton rival, gagne une place, P4."
    sv.update(_snap([_car("Jean Dupont", 3), _car("Paul Martin", 5)]), say, now=30)
    sv.update(_snap([_car("Jean Dupont", 3), _car("Paul Martin", 5)]), say, now=40)
    assert len(said) == 2  # moins de 45 s après la dernière annonce de place
    sv.update(_snap([_car("Jean Dupont", 3), _car("Paul Martin", 5)]), say, now=70)
    assert said[-1] == "Martin, ton rival, perd une place, P5."


def test_question_ou_est_mon_coequipier(tmp_path):
    i18n.set_lang("fr")
    sv = suivi.Suivi(_mem(tmp_path, {"Jean Dupont": "coequipier"}))
    s = _snap([_car("Jean Dupont", 3, gap=4.25), _car("Paul Martin", 5, gap=-1.0)])
    assert sv.reponse("ou est mon coequipier", s) == "Dupont est P3, 4,2 secondes devant toi."
    assert "pas de rival" in sv.reponse("ou sont mes rivaux", s)
    assert sv.reponse("quand mes rivaux vont s arreter", s) is None  # reste la stratégie des rivaux


def test_noter_coequipier_a_la_voix(tmp_path):
    i18n.set_lang("fr")
    m = _mem(tmp_path, {})
    me = {"me": True, "f": 0.5, "name": "Moi", "laps": 3}
    ahead = {"id": 2, "f": 0.52, "name": "Jean Dupont", "laps": 3}
    s = NS(on_track=True, in_pits=False, cars=[me, ahead], session="course", track="Spa", track_len=7000.0, ahead={"name": "Jean Dupont"})
    r = m.reponse("note le pilote devant comme coequipier", s)
    assert r and "coéquipier" in r, r
    assert m.note_of("Jean Dupont") == "coequipier"
    assert m.suffixe({"name": "Jean Dupont"}) == " C'est ton coéquipier."


def test_question_passe_par_la_radio(tmp_path, monkeypatch):
    import questions
    import strategy
    from telemetry import Snapshot

    i18n.set_lang("fr")
    monkeypatch.setattr(suivi.SUIVI, "mem", _mem(tmp_path, {"Jean Dupont": "rival"}))
    s = Snapshot()
    s.session, s.on_track = "course", True
    s.rivals = [_car("Jean Dupont", 2, gap=-3.0)]
    assert questions.answer("Où sont mes rivaux ?", s, strategy.Plan()) == "Dupont est P2, 3,0 secondes derrière toi."
