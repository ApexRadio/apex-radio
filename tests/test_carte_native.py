"""29/12 : carte dessinée à part, avec sa transparence (natmap.py) : autour du tracé, rien (on voit le jeu)."""

import math

import natmap


def _circuit(n=200):
    return [
        [100 * math.cos(2 * math.pi * i / n), 60 * math.sin(2 * math.pi * i / n), 0 if i < n / 3 else 1 if i < 2 * n / 3 else 2]
        for i in range(n)
    ]


def test_autour_du_trace_transparent():
    img = natmap.render_track({"points": _circuit()}, 300, False)
    assert img.size == (300, 300) and img.mode == "RGBA"
    assert img.getpixel((5, 5))[3] == 0 and img.getpixel((150, 150))[3] == 0  # coin et milieu : vides
    x, y = natmap.proj(natmap.box(_circuit()), 100, 0, 1.0)
    assert img.getpixel((round(x), round(y)))[3] > 200  # sur le tracé : bien visible


def test_mode_deplacer_attrapable():
    img = natmap.render_track({"points": _circuit()}, 300, True)
    assert img.getpixel((150, 150))[3] > 0  # léger fond : la souris peut l'attraper partout


def test_voitures_et_couleurs():
    base = natmap.render_track({"points": _circuit()}, 300, False)
    out = natmap.draw_cars(base, [(150.0, 150.0, "#3b82f6", False), (100.0, 100.0, "#ffffff", True)], 300, "#22d3ee")
    assert out.getpixel((150, 150))[:3] == (59, 130, 246) and out.getpixel((100, 100))[:3] == (255, 255, 255)
    assert base.getpixel((150, 150))[3] == 0  # le tracé gardé n'est pas abîmé
    assert natmap.class_color("Hypercar") == "#ef4444" and natmap.class_color("Hypercar", dalto=True) == "#ff8c1a"
    assert natmap.class_color("LMP2") == "#3b82f6" and natmap.class_color("GT3") == "#f59e0b"


def test_prémultiplié_bgra():
    from PIL import Image

    img = Image.new("RGBA", (1, 1), (200, 100, 50, 128))
    assert natmap.premultiplied_bgra(img) == bytes([50 * 128 // 255, 100 * 128 // 255, 200 * 128 // 255, 128])


def test_pas_de_trace_rien_de_dessine():
    img = natmap.render_track({"points": []}, 300, False)
    assert img.getbbox() is None


def test_radar_disque_seulement():
    d = {"radar": {"live": True, "rng": 30, "cars": [{"x": 2, "y": 8, "a": 0, "cls": "LMP2", "cp": 3, "lvl": 0}]}}
    img = natmap.render_radar(d, 260, False)
    assert img.size == (260, 260) and img.getpixel((3, 3))[3] == 0  # coin hors du disque : vide
    assert img.getpixel((100, 70))[3] > 150  # dans le disque : le fond du radar
    assert natmap.render_radar(d, 260, True).getpixel((3, 3))[3] > 0  # mode déplacer : attrapable partout


def test_une_classe_windows_par_fenetre():
    """30/12 : carte et radar partageaient la même classe : le radar n'était jamais dessiné."""
    import inspect

    import natmap

    src = inspect.getsource(natmap.NativeMap._run)
    assert 'lpszClassName = "ApexRadioOverlay"' not in src and "self.kind" in src
