"""30/12 : changer de voix à la voix (« prends la voix de Paul »)."""

import questions
import reglagesvoix
import voice


def p(t):
    return reglagesvoix.parse(questions._norm(t))


def test_phrases_comprises():
    assert p("Prends la voix de Paul") == ("voix", "paul")
    assert p("mets la voix d'Estelle") == ("voix", "estelle")
    assert p("passe sur la voix de Siwis") == ("voix", "siwis")
    assert p("switch to the voice of John") == ("voix", "john")
    assert p("use Kristin's voice") == ("voix", "kristin")


def test_pas_confondu():
    assert p("spotter à la voix") == ("spotter_son", "voix")
    assert p("change de voix") is None
    assert p("pourquoi tu as pris la voix de Paul") is None


def test_prenoms_des_voix():
    assert voice._norm_name("Nicola (Kokoro)") == "nicola"
    assert voice._norm_name("Éloïse") == "eloise"
    noms = {voice._norm_name(d[4]) for k, d in voice.VOICES.items() if d[0] == "fr"}
    assert {"estelle", "paul", "siwis"} <= noms


def test_whisper_ecrit_voie():
    assert p("prends la voie de Paul") == ("voix", "paul")
