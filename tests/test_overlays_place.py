"""30/12 (Paul) : 4 blocs visibles sur 10, les autres perdus hors de l'écran : bouton « Remettre à leur place »."""

import overlays


def test_remettre_a_leur_place():
    saved = []
    o = overlays.Overlays("http://x", {"pos": {"carte": [9000, 9000], "delta": [10, 10]}}, saved.append, lambda: (None, []))
    o.cfg["pos"] = {"carte": [9000, 9000]}
    o.reset_positions()
    assert o.cfg["pos"] == {} and saved and saved[-1]["pos"] == {}


def test_hors_windows_toujours_sur_un_ecran():
    assert overlays.on_a_screen(99999, 99999, 100, 100)


def test_position_gardee_si_ecran_absent():
    """30/12 (Laurent, triple écran) : un bloc cru hors de l'écran garde sa position enregistrée."""
    import inspect

    src = inspect.getsource(overlays.Overlays._create)
    assert 'self.cfg["pos"].pop' not in src


def test_ecrans_hors_windows():
    assert overlays.screens() == "?"


def test_radar_coupe_en_qualif():
    from types import SimpleNamespace as N

    assert overlays.radar_off_in(N(session="qualif"))
    assert not overlays.radar_off_in(N(session="course"))
    assert not overlays.radar_off_in(N(session="essais"))
