"""28/12 (joueurs : « les annonces arrivent tard, spotter et drapeaux ») : une phrase déjà prête part tout de suite,
sans attendre que la voix finisse de calculer la phrase en cours."""

import queue
import threading

import voice


def _voix(monkeypatch):
    v = voice.Voice.__new__(voice.Voice)
    v.enabled, v.quiet, v.volume, v._n, v._busy = True, False, 1.0, 0, "info"
    v._q, v._cut, v._hush, v._now_lock = queue.PriorityQueue(), threading.Event(), threading.Event(), threading.Lock()
    v._spot_cache, v.loaded, v._piper, v._pocket = {}, ("fr", "estelle"), None, object()
    joue = []
    v._play_now = lambda wav: joue.append(wav)
    monkeypatch.setattr(voice.threading, "Thread", lambda target, args, daemon: type("T", (), {"start": lambda self: target(*args)})())
    monkeypatch.setattr(voice.evenements, "noter", lambda *a, **k: None)
    return v, joue


def test_spotter_pret_part_tout_de_suite(monkeypatch):
    v, joue = _voix(monkeypatch)
    v._spot_cache[(v.loaded, v.volume, voice.RADIO_EFFECT, voice.debit("À gauche !", True), "À gauche !")] = b"G"
    v.say("À gauche !", spot=True)
    assert joue == [b"G"] and v._q.empty() and v._cut.is_set()


def test_drapeau_pret_part_tout_de_suite(monkeypatch):
    v, joue = _voix(monkeypatch)
    t = voice.WARM_URGENT[0]
    v._spot_cache[(v.loaded, v.volume, voice.RADIO_EFFECT, voice.debit(t, False, True), t)] = b"J"
    v.say(t, urgent=True)
    assert joue == [b"J"] and v._q.empty()


def test_phrase_pas_prete_passe_par_la_file(monkeypatch):
    v, joue = _voix(monkeypatch)
    v.say("Drapeau jaune secteur 2, voiture arrêtée.", urgent=True)
    v.say("C'est libre !", spot=True)  # « libre » ne coupe personne : il attend
    assert joue == [] and v._q.qsize() == 2


def test_drapeaux_en_cache_sont_les_phrases_dites():
    import inspect

    import strategy

    src = inspect.getsource(strategy)
    assert all(t in src for t in voice.WARM_URGENT)
