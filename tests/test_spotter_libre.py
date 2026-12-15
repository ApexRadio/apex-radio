"""15/12 : plusieurs voitures qui doublent à la suite -> un seul « libre », à la fin."""

import alerts


class V:
    def __init__(self):
        self.dit = []

    def say(self, m, spot=False):
        self.dit.append(m)


def test_pas_de_libre_entre_deux_voitures():
    v = V()
    sp = alerts.Spotter(v)
    t = 0.0
    sp._set(True, False, t)  # 1re voiture à gauche
    t += 2
    sp._set(False, False, t)  # partie
    t += 0.5
    sp._set(False, False, t)
    t += 0.2
    sp._set(True, False, t)  # 2e voiture, avant la fin du délai : pas de « libre »
    t += 2
    sp._set(False, False, t)
    for _ in range(30):
        t += 0.05
        sp._set(False, False, t)
    assert v.dit == ["À gauche !", "C'est libre !"]


def test_libre_quand_plus_personne():
    v = V()
    sp = alerts.Spotter(v)
    sp._set(False, True, 0.0)
    sp._set(False, False, 1.0)
    sp._set(False, False, 1.5)
    assert v.dit == ["À droite !"]
    sp._set(False, False, 2.1)
    assert v.dit == ["À droite !", "C'est libre !"]
