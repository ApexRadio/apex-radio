"""28/12 (un joueur a réinitialisé son PC et perdu ses records) : « Récupérer mes records » depuis le site."""

import json

import pytest

import siteapex

JETON = "J" * 43


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setattr(siteapex, "FILE", tmp_path / "site.json")
    monkeypatch.setattr(siteapex, "RECORDS", tmp_path / "records.json")
    monkeypatch.setattr(siteapex, "_cache", None)
    monkeypatch.setattr(siteapex, "PAUSE", 0)
    monkeypatch.setattr(siteapex, "CFG", {"site_tours": True})
    monkeypatch.setattr(siteapex, "_state", {"waiting": False, "error": "", "sent": 0})
    monkeypatch.setattr(siteapex, "_version", lambda: "1.6.0")
    monkeypatch.setattr(siteapex, "LAPTIMES", None)
    calls, rep = [], {}

    def call(method, path, body=None, token=None, timeout=10):
        calls.append((method, path, body))
        return rep.get(path, (200, {"ok": True, "ameliore": True}))

    monkeypatch.setattr(siteapex, "_call", call)
    siteapex._save({"jeton": JETON, "envoyes": {}})
    return calls, rep, tmp_path / "records.json"


TOURS = [
    # avec la clé d'Apex (envoyé par la 1.6.0)
    {
        "jeu": "acevo",
        "circuit": "Brands Hatch",
        "voiture": "BMW M4 GT3",
        "classe": None,
        "temps_ms": 85123,
        "secteurs": [30000, 25123, 30000],
        "quand": 1798416000000,
        "cle": "Brands Hatch (AC EVO) | AC EVO | BMW M4 GT3",
    },
    # sans clé (envoyé avant) : clé refaite
    {
        "jeu": "lmu",
        "circuit": "Paul Ricard - 3A",
        "voiture": "Porsche 911 GT3 R LMGT3",
        "classe": "GT3",
        "temps_ms": 84773,
        "secteurs": None,
        "quand": 1798466190543,
        "cle": None,
    },
]


def test_records_reviennent(site):
    calls, rep, f = site
    rep["/api/apex/mes-tours"] = (200, {"ok": True, "tours": TOURS})
    r = siteapex.restore()
    assert r == {"ok": True, "added": 2, "better": 0, "total": 2}
    rec = json.loads(f.read_text(encoding="utf-8"))
    b = rec["Brands Hatch (AC EVO) | AC EVO | BMW M4 GT3"]
    assert b["lap"] == 85.123 and b["sectors"] == [30.0, 25.123, 30.0] and b["car"] == "BMW M4 GT3"
    assert rec["Paul Ricard - 3A | GT3 | Porsche 911 GT3 R LMGT3"]["lap"] == 84.773
    # pas renvoyés au site ensuite : déjà dessus, avec leur clé
    calls.clear()
    siteapex.sync()
    assert not [c for c in calls if c[1] == "/api/tours"]


def test_record_d_ici_plus_rapide_garde(site):
    calls, rep, f = site
    f.write_text(json.dumps({"Brands Hatch (AC EVO) | AC EVO | BMW M4 GT3": {"lap": 84.0, "car": "BMW M4 GT3"}}), encoding="utf-8")
    rep["/api/apex/mes-tours"] = (200, {"ok": True, "tours": TOURS[:1]})
    assert siteapex.restore()["added"] == 0
    assert json.loads(f.read_text(encoding="utf-8"))["Brands Hatch (AC EVO) | AC EVO | BMW M4 GT3"]["lap"] == 84.0


def test_records_en_memoire_mis_a_jour(site, monkeypatch):
    calls, rep, f = site
    saved = []
    lt = type("LT", (), {"records": {}, "_save": lambda self: saved.append(dict(self.records))})()
    monkeypatch.setattr(siteapex, "LAPTIMES", lt)
    rep["/api/apex/mes-tours"] = (200, {"ok": True, "tours": TOURS})
    siteapex.restore()
    assert len(lt.records) == 2 and saved


def test_pas_relie_ou_delie(site):
    calls, rep, f = site
    rep["/api/apex/mes-tours"] = (401, {})
    assert siteapex.restore() == {"ok": False, "why": "delie"}
    assert siteapex.restore() == {"ok": False, "why": "not-linked"}


def test_la_cle_part_avec_les_records_et_une_fois_pour_les_anciens(site):
    calls, rep, f = site
    k = "Paul Ricard - 3A | GT3 | Porsche 911 GT3 R LMGT3"
    f.write_text(json.dumps({k: {"lap": 84.773, "car": "Porsche 911 GT3 R LMGT3", "date": "28/12/2026"}}), encoding="utf-8")
    siteapex._save({"jeton": JETON, "envoyes": {k: 84773}})  # déjà envoyé avant la 1.6.0, sans sa clé
    siteapex.sync()
    sent = [c[2] for c in calls if c[1] == "/api/tours"]
    assert len(sent) == 1 and sent[0]["cle"] == k
    calls.clear()
    siteapex.sync()
    assert not [c for c in calls if c[1] == "/api/tours"]  # une seule fois


def test_cle_refaite_selon_le_jeu():
    assert (
        siteapex.rebuild_key({"jeu": "acevo", "circuit": "Monza", "voiture": "Ferrari 296 GT3", "classe": ""})
        == "Monza (AC EVO) | AC EVO | Ferrari 296 GT3"
    )
    assert (
        siteapex.rebuild_key({"jeu": "lmu", "circuit": "Spa", "voiture": "Oreca 07", "classe": "LMP2_ELMS"}) == "Spa | LMP2_ELMS | Oreca 07"
    )
