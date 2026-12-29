"""29/12 (Laurent : « mettre le plus de réglages possible par la voix ») : réglages compris à la voix."""

import i18n
import questions
import reglagesvoix as rv
from quickcmd import PHRASES, TUTO
from strategy import Plan
from telemetry import Snapshot


def P(t):
    return rv.parse(questions._norm(t).strip())


def test_trois_categories_de_conseils():
    assert P("Coupe les conseils de setup") == ("conseils_setup", False)
    assert P("Réactive les conseils setup") == ("conseils_setup", True)
    assert P("Plus de conseils de pilotage") == ("conseils_pilotage", False)
    assert P("Active les conseils de pilotage aussi en course") == ("conseils_pilotage", "toujours")
    assert P("Stop les conseils de pilotage") == ("conseils_pilotage", False)
    assert P("Arrête le coach") == ("conseils_pilotage", False)
    assert P("Conseils de pilotage seulement en essais") == ("conseils_pilotage", "essais")
    assert P("Turn on driving tips in races too") == ("conseils_pilotage", "toujours")
    assert P("Désactive les conseils de course") == ("conseils_course", False)
    assert P("Remets les conseils de stratégie") == ("conseils_course", True)
    assert P("Turn off the setup advice") == ("conseils_setup", False)
    assert P("Disable driving tips") == ("conseils_pilotage", False)


def test_reglages_courants():
    assert P("Coupe le spotter") == ("spotter", False)
    assert P("Spotter en bips") == ("spotter_son", "bips")
    assert P("Remets le spotter à la voix") == ("spotter_son", "voix")
    assert P("Parle plus fort") == ("volume", "+")
    assert P("Baisse le son") == ("volume", "-")
    assert P("Coupe l'effet radio") == ("effet_radio", False)
    assert P("Parle moins") == ("bavard", "discret")
    assert P("Sois taquin") == ("ton", "taquin")
    assert P("Sois sérieux") == ("ton", "sobre")
    assert P("Plus d'annonce des chronos") == ("chrono", False)
    assert P("Donne-moi les écarts à chaque tour") is None  # 29/12 : écarts seulement quand on les demande
    assert P("Coupe le trafic") is None  # 29/12 : le trafic devant est toujours annoncé
    assert P("Menu des stands en automatique") == ("stands", "auto")
    assert P("Affiche le radar") == ("overlay", ("radar", True))
    assert P("Cache la carte") == ("overlay", ("carte", False))
    assert P("Cache tous les overlays") == ("overlays", False)
    assert P("Active le bip au point de freinage") == ("bip_freinage", True)


def test_les_questions_et_ordres_de_course_ne_sont_pas_des_reglages():
    for t in (
        "Combien d'essence ?",
        "Mets 40 litres",
        "Mets les pneus pluie",
        "Pas d'essence au prochain arrêt",
        "Quel est l'écart devant ?",
        "Mon meilleur chrono",
        "Prépare l'arrêt",
        "Change les quatre pneus",
        "Garde les pneus",
        "Répare la carrosserie",
        "Pourquoi tu as coupé le spotter ?",
        "Enregistre le setup",
    ):
        assert P(t) is None, t
    # aucune phrase rapide habituelle (sauf les réglages eux-mêmes) n'est prise pour un réglage
    reglages = {
        "coupe les conseils setup",
        "active les conseils setup",
        "coupe les conseils de pilotage",
        "active les conseils de pilotage",
        "coupe les conseils de course",
        "active les conseils de course",
        "coupe le spotter",
        "active le spotter",
        "spotter en bips",
        "spotter à la voix",
        "plus fort",
        "moins fort",
        "affiche le radar",
        "cache le radar",
        "affiche la carte",
        "cache la carte",
        "coupe l'effet radio",
        "remets l'effet radio",
        "parle moins",
        "parle normalement",
        "coupe the setup advice",
        "turn off the setup advice",
        "turn on the setup advice",
        "turn off driving tips",
        "turn on driving tips",
        "turn off race advice",
        "turn on race advice",
        "turn off the spotter",
        "turn on the spotter",
        "louder",
        "quieter",
        "show the radar",
        "hide the radar",
        "show the map",
        "hide the map",
    }
    for lang in ("fr", "en"):
        for t in PHRASES[lang] + TUTO[lang]:
            if t not in reglages:
                assert P(t) is None, t


def test_reponse_et_application(monkeypatch):
    i18n.set_lang("fr")
    vu = []
    monkeypatch.setattr(rv, "APPLY", lambda k, v: vu.append((k, v)) or "C'est noté.")
    s = Snapshot()
    s.connected = s.on_track = True
    assert questions.answer("Coupe les conseils de setup.", s, Plan()) == "C'est noté."
    assert vu == [("conseils_setup", False)]


def test_phrases_rapides_des_reglages():
    # dans la liste rapide (comprises en un instant, sans perte d'images/s) et bien comprises comme réglages
    for t in (
        "coupe les conseils setup",
        "coupe les conseils de pilotage",
        "coupe les conseils de course",
        "spotter en bips",
        "plus fort",
        "cache la carte",
    ):
        assert t in PHRASES["fr"] and P(t), t
    for t in ("turn off the setup advice", "turn off race advice", "louder", "hide the map"):
        assert t in PHRASES["en"] and P(t), t


def test_trafic_toujours_annonce():
    import annonces

    try:
        a = annonces.load({"trafic": False, "ecarts": "chaque"})
        assert a["trafic"] is True and a["ecarts"] == "demande"  # anciens réglages ignorés (29/12)
    finally:
        annonces.load(None)
