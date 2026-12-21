"""21/12 : voix Pocket (Estelle, Paul) à la place de Jessica et Pierre."""

import pocket
import voice


def test_texte_prepare_comme_pocket_tts():
    assert pocket.prepare("box box, ce tour") == ("Box box, ce tour.", 3)
    assert pocket.prepare("« Libre » : vas-y") == ("Libre , vas-y.", 3)
    assert pocket.prepare("Il te reste six tours d'essence, on rentre au prochain passage")[1] == 1
    assert pocket.prepare("Victoire !")[0] == "Victoire !"


def test_migration_des_voix_retirees():
    c = {"fr": "jessica", "en": "lj"}
    assert voice.migrate_choice(c) == ("Jessica", "Estelle") and c["fr"] == "estelle"
    assert voice.migrate_choice(c) is None  # déjà fait
    c = {"fr": "pierre"}
    assert voice.migrate_choice(c) == ("Pierre", "Paul") and c["fr"] == "paul"
    c = {"fr": "siwis"}
    assert voice.migrate_choice(c) is None and c["fr"] == "siwis"


def test_fichiers_pocket():
    f = voice.Voice._files("paul")
    assert f[0].name == "flow_main_int8.onnx" and f[1].name == "paul.npz" and f[1].parent.name == "voix"
    assert f[0].parent == voice.Voice._files("estelle")[0].parent  # un seul modèle pour les deux voix
    assert voice.DEFAULT["fr"] == "estelle"
    ids = {v["id"] for v in voice.catalog("fr")}
    assert {"estelle", "paul", "siwis"} <= ids and not {"jessica", "pierre"} & ids


def test_chiffres_et_sigles_en_lettres():
    """21/12 (1er essai en jeu) : le modèle lit mal les chiffres (« 39 % » -> « par le 300 ») et les sigles."""
    assert pocket.number_fr(39) == "trente-neuf"
    assert pocket.number_fr(71) == "soixante-et-onze"
    assert pocket.number_fr(80) == "quatre-vingts"
    assert pocket.number_fr(94) == "quatre-vingt-quatorze"
    assert pocket.number_fr(200) == "deux-cents"
    assert pocket.number_fr(1500) == "mille-cinq-cents"
    assert pocket.words_fr("Aéro à 39 pour cent, 3,05 litres") == "Aéro à trente-neuf pour cent, trois virgule zéro cinq litres"
    assert pocket.words_fr("Il te reste 1 tour.") == "Il te reste un tour."
    assert pocket.words_fr("version WEC, P 3") == "version ouèc, pé trois"
    assert pocket.words_fr("L'arrière gauche") == "L'arrière gauche"
