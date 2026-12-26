"""Tracés des records sur le site Apex et tours des autres pilotes dans COMPARER (26/12)."""

import json

import pytest

import compare
import reflap
import siteapex

N = 500


def curves(v=200.0):
    return {"v": [v] * N, "b": [0.0] * N, "t": [1.0] * N, "s": [0.0] * N}


@pytest.fixture
def env(tmp_path, monkeypatch):
    laps = tmp_path / "laps"
    laps.mkdir()
    monkeypatch.setattr(reflap, "LAPS", laps)
    monkeypatch.setattr(compare, "LAPS", laps)
    monkeypatch.setattr(siteapex, "FILE", tmp_path / "site.json")
    monkeypatch.setattr(siteapex, "_cache", None)
    monkeypatch.setattr(siteapex, "CFG", {"site_tours": True, "site_traces": True})
    siteapex._save({"jeton": "jetonessai1234567890abcdefghijkl", "pseudo": "lolotuner", "envoyes": {}})
    calls = []
    monkeypatch.setattr(
        siteapex, "_call", lambda m, p, body=None, token=None, timeout=10: calls.append((m, p, body)) or (200, {"ok": True})
    )
    f = laps / "lmu_Fuji_Speedway_Peugeot_9X8.json"
    f.write_text(
        json.dumps(
            {
                "key": "lmu | Fuji Speedway | Peugeot 9X8",
                "game": "lmu",
                "track": "Fuji Speedway",
                "car": "Peugeot 9X8",
                "wet": False,
                "best": {"lap": 92.5, "L": 4560, **curves()},
                "recent": [],
            }
        ),
        encoding="utf-8",
    )
    return {"calls": calls, "file": f}


REC = {"Fuji Speedway | Hypercar | Peugeot 9X8": {"lap": 92.5, "car": "Peugeot #93", "date": "26/12/2026"}}


def test_trace_envoyee_une_fois_apres_le_chrono(env):
    assert siteapex.sync_traces(REC) == 0  # le chrono n'est pas encore au classement
    d = siteapex._load()
    d["envoyes"] = {"Fuji Speedway | Hypercar | Peugeot 9X8": 92500}
    siteapex._save(d)
    assert siteapex.sync_traces(REC) == 1
    m, path, body = env["calls"][-1]
    assert path == "/api/apex/trace"
    assert body["groupe"] == "Hypercar" and body["temps_ms"] == 92500 and len(body["courbes"]["v"]) == N
    assert body["courbes"]["L"] == 4560
    assert siteapex.sync_traces(REC) == 0  # déjà envoyé


def test_case_decochee_rien_ne_part(env, monkeypatch):
    d = siteapex._load()
    d["envoyes"] = {"Fuji Speedway | Hypercar | Peugeot 9X8": 92500}
    siteapex._save(d)
    monkeypatch.setattr(siteapex, "CFG", {"site_tours": True, "site_traces": False})
    assert siteapex.sync_traces(REC) == 0 and not env["calls"]


def test_pas_de_courbes_pour_un_vieux_record(env):
    rec = {"Fuji Speedway | Hypercar | Peugeot 9X8": {"lap": 91.0, "car": "Peugeot #93"}}
    d = siteapex._load()
    d["envoyes"] = {"Fuji Speedway | Hypercar | Peugeot 9X8": 91000}
    siteapex._save(d)
    assert siteapex.sync_traces(rec) == 0 and not env["calls"]


def test_comparer_charge_le_tour_d_un_pilote_du_site(env, monkeypatch):
    def fake(m, path, body=None, token=None, timeout=10):
        if path.startswith("/api/classement"):
            assert "circuit=Fuji+Speedway" in path
            return 200, {
                "ok": True,
                "groupe": "Hypercar",
                "groupes": [{"groupe": "Hypercar"}],
                "lignes": [{"pseudo": "Max", "voiture": "Toyota GR010", "temps_ms": 91800, "trace": "abcdefgh1234"}],
            }
        assert path == "/api/traces/abcdefgh1234"
        return 200, {
            "ok": True,
            "apexlap": 1,
            "car": "Toyota GR010",
            "driver": "Max",
            "lap": 91.8,
            "date": "2026-12-26 10:00",
            "L": 4560,
            **curves(205.0),
        }

    monkeypatch.setattr(siteapex, "_call", fake)
    name = env["file"].stem
    r = compare.site_list(name)
    assert r["ok"] and r["lignes"][0]["trace"] == "abcdefgh1234" and r["lignes"][0]["lap"] == 91.8
    r = compare.site_load(name, "abcdefgh1234")
    assert r["ok"]
    d = json.loads(env["file"].read_text(encoding="utf-8"))
    assert d["shared"][0]["driver"] == "🌐 Max" and d["shared"][0]["lap"] == 91.8
    assert compare.site_load(name, "../../x")["ok"] is False  # identifiant de tracé refusé


def test_traces_decochees_par_defaut_et_proposees_une_fois(monkeypatch, tmp_path):
    monkeypatch.setattr(siteapex, "CFG", {"site_tours": True})
    u = siteapex.ui()
    assert u["traces"] is False and u["traces_asked"] is False  # la carte d'accueil le propose
    monkeypatch.setattr(siteapex, "CFG", {"site_tours": True, "site_traces": False})
    assert siteapex.ui()["traces_asked"] is True  # « Non merci » : plus de carte
