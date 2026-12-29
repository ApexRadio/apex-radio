"""29/12 : la couleur clé des overlays est le noir pur (WebView2 rend du noir là où la page est transparente) :
les blocs ne doivent jamais dessiner en noir pur, sinon ces morceaux deviendraient des trous."""

import re
from pathlib import Path

import overlays


def test_cle_noir_et_jamais_de_noir_dans_les_blocs():
    assert overlays.KEY == "#000000" and overlays.key_colorref() == 0
    html = (Path(__file__).parent.parent / "ui" / "ov.html").read_text(encoding="utf-8")
    assert not re.search(r"#000\b|#000000\b|rgba\(0, ?0, ?0|\bblack\b", html)
