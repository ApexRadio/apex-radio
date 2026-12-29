"""28/12 (un joueur) : « ce gros carré noir en fond bloque la vision périphérique » (carte du circuit sur le côté)."""

from pathlib import Path

import overlays


def test_couleur_cle():
    assert overlays.key_colorref("#010203") == 0x030201
    assert overlays.key_colorref() == 0  # 29/12 : noir pur


def test_fond_de_fenetre_est_la_couleur_cle():
    src = Path(overlays.__file__).read_text(encoding="utf-8")
    assert "background_color=KEY" in src
    assert "LWA_ALPHA | LWA_COLORKEY" in src


def test_page_sans_fond_et_cle_jamais_dessinee():
    html = (Path(overlays.__file__).parent / "ui" / "ov.html").read_text(encoding="utf-8")
    assert "background: transparent !important" in html
    assert "#010203" not in html.lower()


def test_donnees_pas_attenuees_par_defaut():
    assert overlays.clean({})["alpha"] == 1.0
