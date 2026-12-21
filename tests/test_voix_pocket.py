"""21/12 : voix Pocket (Estelle, Paul) à la place de Jessica et Pierre."""

import pocket
import voice


def test_texte_prepare_comme_pocket_tts():
    assert pocket.prepare("box box, ce tour") == ("Box box, ce tour.", 3)
    assert pocket.prepare("« Libre » : vas-y") == ("Libre , vas-y.", 3)
    assert pocket.prepare("Il te reste six tours d'essence, on rentre au prochain passage")[1] == 1
    assert pocket.prepare("Victoire !")[0] == "Victoire !"


def test_migration_une_seule_fois():
    c = {"fr": "jessica", "en": "lj"}
    assert voice.migrate_choice(c) == "Estelle" and c["fr"] == "estelle"
    c["fr"] = "jessica"  # le pilote revient à Jessica : on ne le force plus
    assert voice.migrate_choice(c) is None and c["fr"] == "jessica"
    c = {"fr": "pierre"}
    assert voice.migrate_choice(c) == "Paul" and c["fr"] == "paul"
    c = {"fr": "siwis"}
    assert voice.migrate_choice(c) is None and c["fr"] == "siwis"


def test_fichiers_pocket():
    f = voice.Voice._files("paul")
    assert f[0].name == "flow_main_int8.onnx" and f[1].name == "paul.npz" and f[1].parent.name == "voix"
    assert f[0].parent == voice.Voice._files("estelle")[0].parent  # un seul modèle pour les deux voix
    assert voice.DEFAULT["fr"] == "estelle"
    ids = {v["id"] for v in voice.catalog("fr")}
    assert {"estelle", "paul", "jessica", "pierre"} <= ids
