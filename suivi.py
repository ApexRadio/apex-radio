"""
Pilotes suivis et meilleur tour en course (01/01/2027, demande d'un joueur d'Automobilista 2).

- Meilleur tour : « Meilleur tour pour Dupont, 1:46.2. » En course, dans ta catégorie, pas avant ton 2e tour,
  au plus une fois toutes les 2 minutes. Coupé par défaut (⚙️ Réglages → Annonces : « Meilleur tour en course »).
- Coéquipier et rivaux : notés comme les pilotes dangereux (« note le pilote devant comme rival », ou ⚙️ Réglages →
  Pilotes notés). En course, l'ingé dit quand ils rentrent au stand et quand ils changent de place ; à la question
  « où est mon coéquipier ? » / « où sont mes rivaux ? », il donne leur place et l'écart.

Seulement les voitures de ta catégorie (les jeux ne donnent les écarts et les places que pour elle).
"""

from __future__ import annotations

import re
import time

import annonces
from i18n import L

FL_EVERY = 120.0  # s entre deux annonces de meilleur tour
FL_FROM_LAP = 2  # pas d'annonce avant ton 2e tour (le départ brasse tout)
POS_STABLE = 8.0  # s : une place doit tenir ce temps avant d'être annoncée (dépassements qui se font et se défont)
POS_EVERY = 45.0  # s entre deux annonces de place pour le même pilote
PIT_EVERY = 60.0  # s entre deux « rentre au stand » pour le même pilote

ASK_RX = (
    r"\b(ou est|ou sont|ou en est|ou en sont|ou se trouve\w*|position de|place de|comment va|comment vont|des nouvelles de"
    r"|quelle place|quelle position)\b.{0,25}\b(coequipier\w*|equipier\w*|rival|rivale|rivaux|rivales)\b"
    r"|\b(where|how)\b.{0,12}\b(is|are|s)\b.{0,12}\b(my )?(teammate\w*|team mate|rivals?)\b"
    r"|\b(mon coequipier|mes rivaux|mon rival|ma rivale|my teammate|my rivals?)\b\s*\?*\s*$"
)


def _laptime(t: float) -> str:
    m, sec = divmod(float(t), 60.0)
    en = f"{sec:04.1f}"
    fr = en.replace(".", ",")
    if m >= 1:
        mn = int(m)
        return L(f"{mn} minute {fr}", f"{mn}:{en}")
    return L(f"{fr} secondes", f"{en} seconds")


def _nom(name) -> str:
    try:
        from alerts import _driver

        return _driver(name) or str(name or "")
    except Exception:
        return str(name or "")


def _qui(note: str, nom: str) -> str:
    """« Dupont, ton coéquipier, » / « Dupont, ton rival, »."""
    if note == "coequipier":
        return L(f"{nom}, ton coéquipier,", f"{nom}, your teammate,")
    return L(f"{nom}, ton rival,", f"{nom}, your rival,")


class Suivi:
    def __init__(self, memoire=None) -> None:
        self.mem = memoire
        self.reset()

    def reset(self) -> None:
        self.fl = None  # meilleur tour de la catégorie connu (temps)
        self.fl_said = -999.0
        self.st: dict = {}  # clé pilote -> {"pits", "pos", "pos_since", "pos_said", "pos_at", "pit_at"}
        self.session_key = None

    def _memoire(self):
        if self.mem is None:
            from pilotes import PILOTES

            self.mem = PILOTES
        return self.mem

    # ------------------------------------------------------------- en piste
    def update(self, s, say, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        key = (getattr(s, "track", ""), getattr(s, "session", ""), getattr(s, "session_id", None))
        if key != self.session_key:
            self.reset()
            self.session_key = key
        if getattr(s, "session", "") != "course" or getattr(s, "done", False) or not getattr(s, "on_track", True):
            return
        rivals = getattr(s, "rivals", None) or []
        self._fastest(s, rivals, say, now)
        self._suivis(s, rivals, say, now)

    def _fastest(self, s, rivals, say, now) -> None:
        mine = getattr(s, "best_lap", None) or None
        best, who = None, None
        for r in rivals:
            b = r.get("best")
            if b and b > 0 and (best is None or b < best):
                best, who = b, r
        if mine and mine > 0 and (best is None or mine < best):
            best, who = mine, None
        if best is None:
            return
        old = self.fl
        self.fl = best if old is None else min(old, best)
        if old is None or best >= old - 0.001:
            return  # premier relevé (on ne l'annonce pas : il date peut-être d'avant) ou pas mieux
        if not annonces.get("meilleur_tour", False):
            return
        if (getattr(s, "laps_done", 0) or 0) < FL_FROM_LAP or now - self.fl_said < FL_EVERY:
            return
        self.fl_said = now
        if who is None:
            say(
                None, L(f"Meilleur tour en course pour toi, {_laptime(best)}. Bravo.", f"Fastest lap for you, {_laptime(best)}. Well done.")
            )
        else:
            nom = _nom(who.get("name"))
            say(None, L(f"Meilleur tour pour {nom}, {_laptime(best)}.", f"Fastest lap for {nom}, {_laptime(best)}."))

    def _suivis(self, s, rivals, say, now) -> None:
        mem = self._memoire()
        if not getattr(mem, "data", None):
            return
        from pilotes import SUIVIS, cle

        moving = (getattr(s, "laps_done", 0) or 0) >= 1 and not getattr(s, "in_pits", False)
        for r in rivals:
            note = mem.note_of(r.get("name"))
            if note not in SUIVIS:
                continue
            k = cle(r.get("name"))
            st = self.st.get(k)
            pits, pos = bool(r.get("in_pits")), r.get("cpos")
            if st is None:  # premier relevé : rien à dire
                self.st[k] = {"pits": pits, "pos": pos, "pos_since": now, "pos_said": pos, "pos_at": -999.0, "pit_at": -999.0}
                continue
            nom = _nom(r.get("name"))
            if pits and not st["pits"] and now - st["pit_at"] > PIT_EVERY:
                st["pit_at"] = now
                say(
                    None,
                    L(f"Ton coéquipier {nom} rentre au stand.", f"Your teammate {nom} is pitting.")
                    if note == "coequipier"
                    else L(f"Ton rival {nom} rentre au stand.", f"Your rival {nom} is pitting."),
                )
            st["pits"] = pits
            if pos != st["pos"]:
                st["pos"], st["pos_since"] = pos, now
            # place stable, changée depuis la dernière annonce, ni lui ni toi au stand (les places bougent au cycle d'arrêts)
            if (
                moving
                and pos
                and pos != st["pos_said"]
                and not pits
                and now - st["pos_since"] >= POS_STABLE
                and now - st["pos_at"] >= POS_EVERY
            ):
                gagne = st["pos_said"] is not None and pos < st["pos_said"]
                st["pos_said"], st["pos_at"] = pos, now
                qui = _qui(note, nom)
                say(
                    None,
                    L(f"{qui} gagne une place, P{pos}.", f"{qui} gains a place, P{pos}.")
                    if gagne
                    else L(f"{qui} perd une place, P{pos}.", f"{qui} loses a place, P{pos}."),
                )

    # ------------------------------------------------------------- questions
    def reponse(self, t: str, s) -> str | None:
        if not re.search(ASK_RX, t):
            return None
        from pilotes import SUIVIS

        mem = self._memoire()
        veut = "coequipier" if re.search(r"equipier|teammate|team mate", t) else "rival"
        notes = [e for e in mem.liste() if e.get("note") == veut]
        if not notes:
            if veut == "coequipier":
                return L(
                    "Tu n'as pas de coéquipier noté. Dis « note le pilote devant comme coéquipier », ou ajoute-le dans les réglages, Pilotes notés.",
                    "You have no teammate marked. Say « mark the driver ahead as teammate », or add him in the settings, Marked drivers.",
                )
            return L(
                "Tu n'as pas de rival noté. Dis « note le pilote devant comme rival », ou ajoute-le dans les réglages, Pilotes notés.",
                "You have no rival marked. Say « mark the driver ahead as rival », or add him in the settings, Marked drivers.",
            )
        out = []
        for r in getattr(s, "rivals", None) or []:
            if mem.note_of(r.get("name")) != veut or veut not in SUIVIS:
                continue
            nom = _nom(r.get("name"))
            pos = r.get("cpos")
            if r.get("in_pits"):
                out.append(L(f"{nom} est au stand, P{pos}.", f"{nom} is in the pits, P{pos}."))
                continue
            g = r.get("gap")
            en = f"{abs(g):.1f}" if g is not None else ""
            fr = en.replace(".", ",")
            if g is None:
                out.append(L(f"{nom} est P{pos}.", f"{nom} is P{pos}."))
            elif g > 0:
                out.append(L(f"{nom} est P{pos}, {fr} secondes devant toi.", f"{nom} is P{pos}, {en} s ahead of you."))
            else:
                out.append(L(f"{nom} est P{pos}, {fr} secondes derrière toi.", f"{nom} is P{pos}, {en} s behind you."))
        if not out:
            if veut == "coequipier":
                return L(
                    "Ton coéquipier n'est pas dans ta catégorie sur cette séance.", "Your teammate isn't in your class in this session."
                )
            return L("Tes rivaux ne sont pas dans ta catégorie sur cette séance.", "Your rivals aren't in your class in this session.")
        return " ".join(out[:4])


SUIVI = Suivi()
