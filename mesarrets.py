"""
Mes arrêts : le pilote programme ses arrêts à l'avance (LMU, demandé par un joueur le 30/12/2026).

« arrêt au tour 15 avec pneus », « arrêt au tour 32 sans pneus », « efface mes arrêts », « quels sont mes arrêts ? ».
En course, Apex suit ce plan au lieu du sien (strategy.Engineer._my_stops) : « box » au bon tour, menu des stands réglé
pour CET arrêt (pneus ou pas), et l'essence calculée pour aller jusqu'à l'arrêt suivant du plan (ou jusqu'au bout).
Si la consommation ne permet pas d'atteindre le tour prévu, il le dit, et rentre plus tôt.

Le plan vaut pour un circuit : il est oublié quand le circuit change. Il est gardé dans la config (clé « mes_arrets »)
pour survivre à un redémarrage d'Apex entre la qualif et la course.
"""

from __future__ import annotations

import re

from i18n import L

_UNITS = {
    "un": 1,
    "une": 1,
    "deux": 2,
    "trois": 3,
    "quatre": 4,
    "cinq": 5,
    "six": 6,
    "sept": 7,
    "huit": 8,
    "neuf": 9,
    "dix": 10,
    "onze": 11,
    "douze": 12,
    "treize": 13,
    "quatorze": 14,
    "quinze": 15,
    "seize": 16,
}
_TENS = {"vingt": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60}


def number(t: str) -> int | None:
    """« 15 », « quinze », « vingt deux », « trente et un » -> nombre (1 à 99), sinon None."""
    t = t.strip()
    if t.isdigit():
        return int(t)
    w = [x for x in t.split() if x != "et"]
    if not w:
        return None
    if len(w) == 1:
        return _UNITS.get(w[0]) or _TENS.get(w[0])
    if len(w) == 2 and w[0] in _TENS:
        if w[1] in _UNITS:
            return _TENS[w[0]] + _UNITS[w[1]]
        if w[1] == "dix" and w[0] == "soixante":
            return 70
    return None


_NUM = r"(\d{1,3}|(?:(?:vingt|trente|quarante|cinquante|soixante)(?: et)?(?: (?:un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize))?)|un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize)"
ADD = re.compile(
    r"\b(arret|stop|box|ravito|ravitaillement|pit)\b.{0,25}?\b(?:au |a |en |on )?(?:tour|lap) " + _NUM + r"\b",
)
CLEAR = re.compile(
    r"\b(efface|supprime|annule|oublie|vide|enleve|clear|delete|cancel|forget)\w*\b.{0,15}\b(mes|les|tous les|my|the)? ?(arrets|stops)\b"
)
LIST = re.compile(
    r"\b(quels? sont|c est quoi|rappelle|redis|liste|donne|dis)\w*\b.{0,15}\bmes arrets\b|^mes arrets\b|\bwhat are my (pit )?stops\b|\bmy (pit )?stops\b"
)


def parse(t: str):
    """Texte normalisé (questions._norm) -> ("add", tour, pneus) / ("clear",) / ("list",) / None.
    pneus : True (« avec pneus », « 4 pneus »), False (« sans pneus », « on garde les pneus »), None (rien dit)."""
    if CLEAR.search(t):
        return ("clear",)
    m = ADD.search(t)
    if m:
        lap = number(m.group(2))
        if not lap or lap > 999:
            return None
        if re.search(r"\b(sans|pas de|garde|garder|on garde|no|without|keep)\b.{0,15}\b(pneus?|gommes?|tyres?|tires?)\b", t):
            tyres = False
        elif re.search(r"\b(pneus?|gommes?|tyres?|tires?)\b", t):
            tyres = True
        else:
            tyres = None
        return ("add", lap, tyres)
    if LIST.search(t):
        return ("list",)
    return None


class MyStops:
    def __init__(self, cfg: dict | None = None, save=None) -> None:
        self.cfg = cfg if cfg is not None else {}
        self.save = save  # fonction qui enregistre la config (app.save_config)
        d = self.cfg.get("mes_arrets") or {}
        self.track = d.get("track")
        self.stops = [dict(x) for x in d.get("stops") or [] if isinstance(x, dict) and x.get("lap")]

    def _store(self) -> None:
        self.cfg["mes_arrets"] = {"track": self.track, "stops": self.stops}
        if self.save:
            try:
                self.save(self.cfg)
            except Exception:
                pass

    def for_track(self, track: str | None) -> list:
        """Les arrêts du plan pour ce circuit (oubliés si le circuit a changé)."""
        if track and self.track and track != self.track and self.stops:
            self.stops, self.track = [], track
            self._store()
        return self.stops

    def add(self, lap: int, tyres, track: str | None) -> None:
        self.for_track(track)
        self.track = track or self.track
        self.stops = [x for x in self.stops if x["lap"] != lap] + [{"lap": lap, "tyres": tyres}]
        self.stops.sort(key=lambda x: x["lap"])
        self._store()

    def clear(self) -> None:
        self.stops = []
        self._store()

    def next_stop(self, laps_done: int, track: str | None):
        """Le prochain arrêt du plan (tour > tours déjà faits), et celui d'après (pour l'essence)."""
        rest = [x for x in self.for_track(track) if x["lap"] > laps_done]
        return (rest[0] if rest else None), (rest[1] if len(rest) > 1 else None)

    def text(self) -> str:
        if not self.stops:
            return L(
                "Tu n'as pas d'arrêt programmé. Dis par exemple : arrêt au tour 15 avec pneus.",
                "You have no planned stop. Say for example: stop on lap 15 with tyres.",
            )
        parts = []
        for x in self.stops:
            n = x["lap"]
            if x.get("tyres") is True:
                parts.append(L(f"tour {n} avec pneus", f"lap {n} with tyres"))
            elif x.get("tyres") is False:
                parts.append(L(f"tour {n} sans pneus", f"lap {n} without tyres"))
            else:
                parts.append(L(f"tour {n}", f"lap {n}"))
        if len(parts) == 1:
            return L(f"Un arrêt programmé : {parts[0]}.", f"One planned stop: {parts[0]}.")
        return L(f"{len(parts)} arrêts programmés : {', '.join(parts)}.", f"{len(parts)} planned stops: {', '.join(parts)}.")

    def added_text(self, lap: int, tyres) -> str:
        if tyres is True:
            return L(f"C'est noté : arrêt au tour {lap}, avec 4 pneus neufs.", f"Copy: stop on lap {lap}, with four new tyres.")
        if tyres is False:
            return L(f"C'est noté : arrêt au tour {lap}, on garde les pneus.", f"Copy: stop on lap {lap}, we keep the tyres.")
        return L(f"C'est noté : arrêt au tour {lap}.", f"Copy: stop on lap {lap}.")
