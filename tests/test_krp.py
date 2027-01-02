"""01/01/2027 : Kart Racing Pro, lu par le plugin d'Apex (mémoire partagée « Local\\ApexRadioKRP »)."""

import ctypes as C
import pathlib

import krp


class FakePage:
    def __init__(self, sm):
        self.sm = sm

    def open(self):
        return True

    def read(self):
        return krp.Shared.from_buffer_copy(bytes(self.sm))


def _sm():
    sm = krp.Shared()
    sm.version, sm.state, sm.tick = krp.VERSION, 3, 5
    sm.driver, sm.kart, sm.category, sm.track_name = b"Moi Pilote", b"KZ2", b"KZ2", b"Lonato"
    sm.track_length, sm.event_type, sm.session, sm.session_state = 1200.0, 2, 7, 16
    sm.session_length, sm.session_time, sm.max_fuel, sm.fuel = 0, 300_000, 9.0, 6.5
    sm.session_laps, sm.track_pos, sm.speed, sm.best_lap, sm.last_lap = 20, 0.5, 30.0, 47_300, 47_800
    names = [b"Jean Dupont", b"Moi Pilote", b"Paul Martin"]
    for i, (nm, gap) in enumerate(zip(names, (0, 1500, 2700))):
        e = sm.entries[i]
        e.race_num, e.name, e.kart, e.active, e.pos = 10 + i, nm, b"KZ2", 1, i + 1
        e.num_laps, e.gap, e.best_lap, e.track_pos = 6, gap, 47_000 + 100 * i, 0.5
    sm.num_entries = 3
    return sm


def test_meme_structure_que_le_plugin_c():
    src = (pathlib.Path(__file__).parent.parent / "plugins" / "krp" / "apexradio_krp.c").read_text(encoding="utf-8")
    assert "Local\\\\ApexRadioKRP" in src and f"#define APEX_VERSION {krp.VERSION}" in src
    assert C.sizeof(krp.Shared) == 10888 and C.sizeof(krp.Entry) == 200  # vérifié avec le compilateur C (01/01)


def test_lecture_course():
    sm = _sm()
    page = FakePage(sm)
    src = krp.KRPSource(page)
    src._installed = True
    assert not src.read().connected  # 1re lecture : la mémoire peut dater d'une partie fermée
    sm.tick += 1
    src._sm = None
    s = src.read()
    assert s.connected and s.game == "krp" and s.session == "course" and s.game_phase == 5
    assert s.track == "Lonato (KRP)" and s.max_laps == 20 and s.laps_done == 6 and s.position == 2
    assert s.best_lap == 47.3 and abs(s.fuel - 6.5) < 1e-6 and s.fuel_capacity == 9.0
    assert s.ahead["name"] == "Jean Dupont" and abs(s.gap_class_ahead - 1.5) < 1e-6
    assert s.behind["name"] == "Paul Martin" and abs(s.gap_class_behind - 1.2) < 1e-6
    assert [r["cpos"] for r in s.rivals] == [1, 3]


def test_seances():
    assert krp.session_of(2, 2) == ("qualif", 5)
    assert krp.session_of(2, 1)[0] == "essais" and krp.session_of(1, 0)[0] == "essais"
    assert krp.session_of(2, 4)[0] == "course" and krp.session_of(4, 2)[0] == "course"
    assert krp.phase_of(1024) == 8 and krp.phase_of(16) == 5 and krp.phase_of(256) == 4


def test_installe_le_plugin(tmp_path):
    game = tmp_path / "Kart Racing Pro"
    (game / "plugins").mkdir(parents=True)
    dlo = tmp_path / krp.DLO
    dlo.write_bytes(b"v1")
    assert "copié" in krp.install_plugin(game, dlo)
    assert krp.install_plugin(game, dlo) == ""  # déjà là, identique
    dlo.write_bytes(b"v2")
    assert "copié" in krp.install_plugin(game, dlo) and (game / "plugins" / krp.DLO).read_bytes() == b"v2"
