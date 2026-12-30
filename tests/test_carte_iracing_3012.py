"""30/12 (joueur iRacing) : carte du Pit Wall et de l'accueil réduite à un point au milieu."""

from types import SimpleNamespace as NS

import trackmap


def test_carte_en_un_point_refusee():
    assert not trackmap.plausible([[0.0, 0.0, 0]] * 400)
    rond = [[300 * __import__("math").cos(i / 64), 300 * __import__("math").sin(i / 64), 0] for i in range(400)]
    assert trackmap.plausible(rond)


def test_voitures_sans_position_pas_apprises(tmp_path, monkeypatch):
    monkeypatch.setattr(trackmap, "MAPS", tmp_path)
    m = trackmap.TrackMap()
    cars = [{"pits": False, "f": i / 400, "x": 0.0, "z": 0.0, "s": 0, "nomap": True} for i in range(400)]
    for _ in range(trackmap.SAMPLES):
        m.update(NS(on_track=True, track="Charlotte Roval", cars=cars))
    assert m.coverage() == 0 and not list(tmp_path.iterdir())
