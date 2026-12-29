"""29/12 : la carte est découpée à la forme du circuit (le carré sombre restait malgré la couleur clé)."""

from pathlib import Path

import overlays


def test_carte_decoupee():
    html = (Path(overlays.__file__).parent / "ui" / "ov.html").read_text(encoding="utf-8")
    assert "mapShape(P);" in html and "api.shape(rects, innerWidth)" in html and "api.shape(null, innerWidth)" in html
    assert hasattr(overlays._Api, "shape") and hasattr(overlays.Overlays, "shape")


def test_decoupe_sans_windows_ne_fait_rien():
    o = overlays.Overlays("http://x", {}, lambda c: None, lambda: (None, []))
    o.shape("carte", [[0, 0, 5, 5]], 300)  # hors Windows : aucun effet, aucune erreur
