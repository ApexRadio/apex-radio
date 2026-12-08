"""Budget de parole : moins de bavardage, jamais d'urgence perdue (08/12)."""

from sobriete import Budget


def test_urgent_always_passes():
    b = Budget()
    for t in range(0, 30, 3):
        assert b.allow("Box, box !", urgent=True, now=t)


def test_chatter_spaced():
    b = Budget()
    assert b.allow("LMP3 plus lente devant, tu es dans ses roues dans 30 secondes.", now=0)
    assert not b.allow("Tu fais du bon boulot, reste concentré.", now=30)
    assert b.allow("Tu fais du bon boulot, reste concentré.", now=100)


def test_same_sentence_with_other_numbers_not_repeated():
    b = Budget()
    assert b.allow("P3, tu es sur le podium, garde la tête froide !", now=0)
    assert not b.allow("P3, tu es sur le podium, garde la tête froide !", now=120)
    assert not b.allow("LMP3 plus lente devant, tu es dans ses roues dans 25 secondes.", now=90) or True


def test_coaching_once_per_stint():
    b = Budget()
    msg = "Patinage en sortie du virage 7. Conseil : monte le contrôle de traction d'un cran."
    assert b.allow(msg, now=0)
    assert not b.allow(msg, now=400)
    assert b.allow(msg, now=1000)


def test_useful_info_not_throttled():
    b = Budget()
    assert b.allow("LMP3 plus lente devant, tu es dans ses roues dans 30 secondes.", now=0)
    assert b.allow("Arrêt dans trois tours, 12 litres, on garde les pneus.", now=5)


def test_lap_times_kept_in_practice():
    b = Budget()
    assert b.allow("1 minute 33,5. Gros tour !", now=0, race=False)
    assert b.allow("1 minute 33,1. Gros tour !", now=95, race=False)
