"""01/01/2027 (joueur LMU) : parler en tours plutôt qu'en pourcentage d'énergie."""

import i18n
import questions
import strategy
from telemetry import Snapshot


def _setup(monkeypatch, energy=0.2):
    got = []
    monkeypatch.setattr(questions, "AMOUNT_SET", lambda litres, en: got.append((litres, en)) or True)
    s = Snapshot()
    s.session, s.on_track, s.energy, s.fuel, s.fuel_capacity = "course", True, energy, 20.0, 110.0
    p = strategy.Plan()
    p.ready, p.energy_per_lap, p.fuel_per_lap = True, 0.1, 7.7
    return s, p, got


def test_energie_pour_n_tours(monkeypatch):
    i18n.set_lang("fr")
    s, p, got = _setup(monkeypatch)
    for phrase in ("Mets-moi de quoi faire 8 tours.", "Remets 8 tours d'énergie.", "Il me faut assez pour 8 tours."):
        got.clear()
        r = questions.answer(phrase, s, p)
        assert got and abs(got[0][1] - 0.85) < 1e-6 and got[0][0] is None, (phrase, r, got)
        assert "de quoi faire 8 tours" in r, r


def test_pas_confondu_avec_le_tour_d_arret(monkeypatch):
    i18n.set_lang("fr")
    s, p, got = _setup(monkeypatch)
    assert questions.answer("Combien d'énergie pour 8 tours ?", s, p) == "Pour 8 tours, il faut l'énergie à 85 %."
    for phrase in ("Box dans 3 tours ?", "Combien d'énergie pour 8 tours ?", "On tient 8 tours ?"):
        questions.answer(phrase, s, p)
        assert not got, phrase


def test_deja_assez(monkeypatch):
    i18n.set_lang("fr")
    s, p, got = _setup(monkeypatch, energy=0.9)
    r = questions.answer("Mets de quoi faire 5 tours.", s, p)
    assert not got and "déjà de quoi faire 9 tours" in r, r


def test_annonces_en_tours():
    i18n.set_lang("fr")
    assert strategy.energy_txt(0.63, 0.097) == "énergie à 63 %, de quoi faire 6 tours"
    assert strategy.energy_txt(0.63, None) == "énergie à 63 %"
    import pitmenu

    menu = [{"name": "VIRTUAL ENERGY:", "PMC Value": 6, "currentSetting": 0, "settings": [{"text": f"{i}%"} for i in range(101)]}]
    _, changes = pitmenu.plan_menu(menu, 60.0, None, "", None, 0.63, 0.1, None, 0.097)
    assert "énergie à 63 % (6 tours)" in changes, changes


def test_essence_pour_n_tours(monkeypatch):
    i18n.set_lang("fr")
    s, p, got = _setup(monkeypatch)
    s.energy = None
    r = questions.answer("Mets de l'essence pour 6 tours.", s, p)
    assert got and abs(got[0][0] - 6.5 * 7.7) < 0.01, (r, got)
    assert "50 litres" in r and "6 tours" in r, r
