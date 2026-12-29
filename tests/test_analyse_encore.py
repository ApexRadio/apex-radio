"""29/12 : « j'analyse encore » dit combien de tours l'ingé a déjà, et ce qu'il manque."""

import i18n
from behavior import analysing


def test_analyse_encore_dit_ou_on_en_est():
    i18n.set_lang("fr")
    assert "pas encore de tour complet" in analysing(0)
    assert "j'ai un tour" in analysing(1)
    assert "encore un" in analysing(2)
    i18n.set_lang("en")
    assert "one more" in analysing(2)
    i18n.set_lang("fr")
