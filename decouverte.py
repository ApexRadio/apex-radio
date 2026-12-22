"""
Tuto d'Apex (« mode découverte ») : en 5 minutes, l'ingé présente ses 20 fonctions, une par une.

22/12, demandé par Laurent après un premier essai :
- au lancement d'Apex, une fenêtre demande « tu veux faire le tuto ? » (plus tard : il est dans les Réglages) ;
- le tuto demande d'aller dans un week-end de course et de lancer une course de 5 minutes ;
- pendant le tuto, l'ingé ne parle QUE du tuto (le reste de la radio se tait, sauf le spotter et l'urgent) ;
- le tableau de bord montre l'étape en cours (« Étape 9 / 20 ») et ce qu'il faut faire.

Étapes 1 à 4 au garage, 5 à 14 en piste, 15 à 20 de retour au garage après la course.
Une étape « à essayer » attend que le pilote dise la phrase (30 s au plus), puis on passe à la suivante.
Une fonction déjà utilisée (question posée, page ouverte) saute son étape.
Le pilote garde la main : « lance / arrête / reprends / recommence le tuto ».

L'état est gardé dans Documents\\Apex Radio\\decouverte.json.
"""

from __future__ import annotations

import json
import re
import time
import unicodedata
from pathlib import Path

from i18n import L

TRY_WINDOW = 30.0  # s pour essayer la phrase proposée, avant de passer à la suite
GAP = 8.0  # s de silence entre deux étapes
GAP_AFTER_TRY = 3.0  # s après la réponse quand le pilote a bien essayé
WARMUP_GREEN = 20.0  # s après le départ de la course : pas de tuto pendant le premier freinage
TOTAL = 20
GARAGE, TRACK, AFTER = range(1, 5), range(5, 15), range(15, 21)
PRAISE = [
    ("Parfait, c'est ça ! ", "Perfect, that's it! "),
    ("Nickel ! ", "Spot on! "),
    ("Exactement. ", "Exactly. "),
    ("Voilà, c'est ça. ", "There you go. "),
]


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", (t or "").lower().replace("’", "'"))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


# ce que le pilote dit qui « coche » une étape (même s'il ne l'a jamais entendue : pas de redite)
INTENTS = {
    1: r"radio check|tu m'entends|m'entends tu|can you hear|hear me",
    2: r"meteo|pluie|pleuv|weather|\brain\b",
    3: r"^\W*silence\b|tais.?toi|^\W*quiet\b",
    5: r"essence|carburant|\bfuel\b|\bconso",
    6: r"pneu|\btyre|\btire",
    8: r"perds? du temps|ou je perds|secteur|losing time|where am i (slow|losing)|sector",
    10: r"perds? l'avant|perds? l'arriere|sous.?vir|survir|losing the (front|rear)|understeer|oversteer",
    11: r"le point|fais.?moi le point|\bupdate\b|summary|how are we",
    13: r"ecart|\bgap",
    14: r"prepare.*(arret|stand|plein)|quand.*rentre|a quel tour.*(arret|stand)|when (do|should) i (pit|box)|prepare the (pit|stop)",
}

# étape : (moment, texte, essai à faire ?)
STEPS = {
    1: (
        "garage",
        lambda: L(
            "Salut, je suis ton ingénieur de course. Pour me parler, appuie sur ton bouton radio, parle, puis relâche. Essaie : dis « radio check ».",
            "Hi, I'm your race engineer. To talk to me, press your radio button, speak, then let go. Try it: say \"radio check\".",
        ),
        True,
    ),
    2: (
        "garage",
        lambda: L(
            "Parfait ! Tu peux me demander plein de choses. Essaie : « quelle météo ».",
            "Great! You can ask me lots of things. Try: \"what's the weather\".",
        ),
        True,
    ),
    3: (
        "garage",
        lambda: L(
            "Si je parle trop, dis « silence ». Pour me réveiller, dis « reparle ».",
            'If I talk too much, say "quiet". To wake me up, say "talk again".',
        ),
        False,
    ),
    4: (
        "garage",
        lambda: L(
            "Mon tableau de bord est aussi sur ton téléphone : l'adresse est dans la fenêtre d'Apex.",
            "My dashboard is on your phone too: the address is in the Apex window.",
        ),
        False,
    ),
    5: (
        "essais",
        lambda: L(
            "Demande-moi ton essence quand tu veux. Essaie : « combien d'essence ».",
            'Ask me about your fuel any time. Try: "how much fuel".',
        ),
        True,
    ),
    6: (
        "essais",
        lambda: L(
            "Pour tes pneus, demande-moi « comment sont mes pneus ».",
            'For your tyres, ask me "how are my tyres".',
        ),
        True,
    ),
    7: (
        "essais",
        lambda: L(
            "Quand une voiture est à côté de toi, mon spotter te prévient. Tu préfères des bips ? Réglages, Annonces.",
            "When a car is alongside, my spotter tells you. Prefer beeps? Settings, Calls.",
        ),
        False,
    ),
    8: (
        "essais",
        lambda: L(
            "Je compare chaque tour à ton meilleur. Demande-moi « où je perds du temps ».",
            'I compare every lap to your best. Ask me "where am I losing time".',
        ),
        True,
    ),
    9: (
        "essais",
        lambda: L(
            "En essais, je te donne des conseils de pilotage. En course, je me tais.",
            "In practice I give you driving tips. In the race, I keep quiet.",
        ),
        False,
    ),
    10: (
        "essais",
        lambda: L(
            "Un souci avec la voiture ? Dis « je perds l'avant » ou « je perds l'arrière » : je te dis si c'est le pilotage ou le réglage.",
            'Trouble with the car? Say "I\'m losing the front" or "I\'m losing the rear": I\'ll tell you if it\'s driving or setup.',
        ),
        True,
    ),
    11: (
        "essais",
        lambda: L("Pour tout savoir d'un coup, dis « fais-moi le point ».", 'To hear everything at once, say "give me an update".'),
        True,
    ),
    12: (
        "course",
        lambda: L(
            "En course, je ne dis que l'essentiel, comme un vrai ingénieur.",
            "In the race, I only say what matters, like a real engineer.",
        ),
        False,
    ),
    13: (
        "course",
        lambda: L("Pour les écarts, dis « l'écart devant » ou « l'écart derrière ».", 'For gaps, say "gap ahead" or "gap behind".'),
        True,
    ),
    14: ("course", lambda: L("", ""), True),  # texte selon le jeu, voir _text
    15: (
        "apres",
        lambda: L(
            "Après chaque séance, ton débrief est sur le tableau de bord, page Débrief : chronos, essence et pneus.",
            "After each session, your debrief is on the dashboard, Debrief page: lap times, fuel and tyres.",
        ),
        False,
    ),
    16: (
        "apres",
        lambda: L(
            "Tu peux te comparer à un autre pilote : page Comparer, en important son tour.",
            "You can compare yourself with another driver: Compare page, by importing their lap.",
        ),
        False,
    ),
    17: (
        "apres",
        lambda: L(
            "J'ai des conseils de réglage pour toi : page Atelier setup. Je ne touche jamais à tes setups.",
            "I have setup tips for you: Setup workshop page. I never touch your setups.",
        ),
        False,
    ),
    18: (
        "apres",
        lambda: L(
            "Je peux afficher des infos par-dessus le jeu, et dans OBS : Réglages, Overlays.",
            "I can show info on top of the game, and in OBS: Settings, Overlays.",
        ),
        False,
    ),
    19: (
        "apres",
        lambda: L(
            "Pour une endurance à plusieurs, prépare tes relais dans la page Relais.",
            "For a team endurance race, plan your stints on the Stints page.",
        ),
        False,
    ),
    20: (
        "apres",
        lambda: L(
            "Tu as fait le tour de ce que je sais faire. Une idée pour m'améliorer ? Viens sur le Discord. Et si tu veux soutenir Apex, il y a Patreon et Ko-fi.",
            "You've seen everything I can do. An idea to make me better? Come to the Discord. And if you want to support Apex, there's Patreon and Ko-fi.",
        ),
        False,
    ),
}

PAGES = {"tel": 4, "debrief": 15, "compare": 16, "atelier": 17, "overlay": 18, "relais": 19}


def _text(n: int, game: str = "lmu") -> str:
    if n == 14:
        if game == "lmu":
            return L(
                "Pour ton arrêt, dis « prépare-moi l'arrêt » : je règle le menu des stands.",
                'For your stop, say "prepare the pit stop": I\'ll set the pit menu.',
            )
        return L("Pour savoir quand rentrer, dis « quand est-ce que je rentre ».", 'To know when to pit, say "when do I pit".')
    return STEPS[n][1]()


class Decouverte:
    def __init__(self, path: Path | None = None, new_install: bool = False) -> None:
        if path is None:
            from paths import DATA

            path = DATA / "decouverte.json"
        self.path = Path(path)
        st = {}
        try:
            st = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            pass
        self.on = bool(st.get("on", False))  # tuto en cours
        self.done: set[int] = set(st.get("done", []))  # fonctions essayées ou présentées
        self.shown: set[int] = set(st.get("shown", []))  # étapes déjà dites
        # « todo » : la fenêtre « tu veux faire le tuto ? » s'ouvre au lancement ; « done » : il a répondu
        self.offer = st.get("offer", "todo")
        self.cur: int | None = None  # étape dite, en attente d'essai
        self.cur_t = -1e9
        self.last_t = -1e9  # dernière phrase du tuto
        self.intro = False  # phrase d'accueil à dire
        self._green = None
        self._praise = 0
        self.spot_seen = self.tip_seen = False  # (gardés pour app.py)
        if not st:
            self.save()

    # ------------------------------------------------------------ état
    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            data = {"on": self.on, "done": sorted(self.done), "shown": sorted(self.shown), "offer": self.offer}
            self.path.write_text(json.dumps(data), encoding="utf-8")
        except Exception:
            pass

    def _passed(self, n: int) -> bool:
        return n in self.done or n in self.shown

    def _skip(self, n: int, game: str) -> bool:
        return n == 17 and game != "lmu"  # l'atelier setup n'existe que pour LMU

    def _next_n(self, game: str = "lmu") -> int | None:
        for n in range(1, TOTAL + 1):
            if not self._passed(n) and not self._skip(n, game):
                return n
        return None

    def _hint(self, game: str = "lmu") -> str:
        if self.cur is not None:
            return L("À toi : appuie sur ton bouton radio et dis la phrase.", "Your turn: press your radio button and say the phrase.")
        n = self._next_n(game)
        if n is None:
            return ""
        if n in GARAGE:
            return L("Au garage, écoute l'ingé.", "In the garage, listen to the engineer.")
        if n in TRACK:
            return L(
                "Lance un week-end de course avec une course de 5 minutes, et prends la piste.",
                "Start a race weekend with a 5-minute race, and go on track.",
            )
        return L("Finis la course, puis reviens au garage.", "Finish the race, then go back to the garage.")

    def info(self, game: str = "lmu") -> dict:
        """Pour la fenêtre du lancement et la carte « Tuto » du tableau de bord."""
        steps = []
        for n in range(1, TOTAL + 1):
            st = "cur" if n == self.cur else "done" if n in self.done else "seen" if n in self.shown else "todo"
            steps.append({"n": n, "state": st, "text": _text(n, game)})
        nxt = self.cur or self._next_n(game)
        passed = sum(1 for n in range(1, TOTAL + 1) if self._passed(n) or self._skip(n, game))
        return {
            "on": self.on,
            "ask": self.offer == "todo",
            "step": nxt or TOTAL,
            "passed": passed,
            "done": len(self.done),
            "total": TOTAL,
            "text": _text(nxt, game) if nxt else "",
            "hint": self._hint(game) if self.on else "",
            "steps": steps,
        }

    def _check(self, n: int) -> None:
        if n not in self.done:
            self.done.add(n)
            self.save()

    # ------------------------------------------------------------ commandes
    def start(self, reset: bool = False, now: float | None = None) -> None:
        """Lance le tuto (fenêtre du lancement, bouton des Réglages, « lance le tuto »)."""
        now = time.monotonic() if now is None else now
        if reset or self._next_n() is None:
            self.done, self.shown = set(), set()
        self.on, self.offer, self.intro, self.cur = True, "done", True, None
        self.last_t = now - GAP
        self.save()

    def later(self) -> None:
        """« Plus tard » dans la fenêtre du lancement : le tuto attend dans les Réglages."""
        self.offer = "done"
        self.save()

    def stop(self) -> None:
        self.on, self.offer, self.cur = False, "done", None
        self.save()

    # ------------------------------------------------------------ ce que fait le pilote
    def page(self, name: str) -> None:
        """Une page du tableau de bord est ouverte (débrief, comparer, atelier, relais, téléphone) ou un overlay activé."""
        n = PAGES.get(name)
        if n:
            self._check(n)

    def heard(self, text: str, now: float | None = None) -> tuple[str | None, str]:
        """Le pilote a parlé. Renvoie (réponse à la place d'Apex ou None, préfixe à ajouter à la réponse normale)."""
        now = time.monotonic() if now is None else now
        t = _norm(text)
        if re.search(r"(arrete|stop|coupe).{0,12}(tuto|decouverte|tutorial)", t):
            self.stop()
            return L(
                "D'accord, j'arrête le tuto. Tu le retrouves dans les Réglages.", "OK, tutorial stopped. You'll find it in Settings."
            ), ""
        if re.search(r"(recommence|reset|restart|redemarre).{0,12}(tuto|decouverte|tutorial)", t):
            self.start(reset=True, now=now)
            return L("C'est reparti de zéro.", "Starting over."), ""
        if re.search(r"(reprends|resume|relance|continue|lance|commence|start|demarre|fais.?moi).{0,12}(tuto|decouverte|tutorial)", t):
            self.start(now=now)
            return L("D'accord, on y va.", "OK, let's go."), ""
        if re.search(r"qu'?est.?ce que tu sais faire|que sais.?tu faire|tu sais faire quoi|what can you do|what do you do", t):
            if self.on:
                return None, ""
            return L(
                "Plein de choses ! Pour tout voir en 5 minutes, dis « lance le tuto ».",
                'Lots of things! To see it all in 5 minutes, say "start the tutorial".',
            ), ""
        # une fonction utilisée : on coche (et on félicite si c'était l'étape en cours)
        prefix = ""
        for n, pat in INTENTS.items():
            if re.search(pat, t):
                was_cur = self.on and n == self.cur
                self._check(n)
                if was_cur:
                    self.cur = None
                    self.last_t = now - GAP + GAP_AFTER_TRY  # la suite vient vite, après la réponse
                    prefix = L(*PRAISE[self._praise % len(PRAISE)])
                    self._praise += 1
        return None, prefix

    # ------------------------------------------------------------ ce qu'Apex dit
    def tick(self, s, now: float | None = None, quiet: bool = True, **_) -> str | None:
        """Appelée à chaque lecture du jeu. Renvoie la phrase du tuto à dire, ou None."""
        now = time.monotonic() if now is None else now
        if not self.on:
            return None
        import i18n

        if i18n.LANG not in ("fr", "en"):
            return None  # les phrases à essayer ne sont reconnues qu'en français et en anglais pour l'instant
        game = getattr(s, "game", "lmu")
        if self.intro and quiet:
            self.intro = False
            self.last_t = now
            n = self._next_n(game)
            if n is None or n == 1:
                return L(
                    "C'est parti pour le tuto, il dure 5 minutes. Lance un week-end de course avec une course de 5 minutes. "
                    "Pendant le tuto, je ne te parle que de lui.",
                    "Here we go, the tutorial takes 5 minutes. Start a race weekend with a 5-minute race. "
                    "During the tutorial, that's all I'll talk about.",
                )
            return L(
                f"On reprend le tuto à l'étape {n}. Pendant le tuto, je ne te parle que de lui.",
                f"Back to the tutorial, step {n}. During the tutorial, that's all I'll talk about.",
            )
        if not getattr(s, "connected", False) or not quiet:
            return None
        # en attente d'un essai : on laisse le temps au pilote
        if self.cur is not None:
            if now - self.cur_t < TRY_WINDOW:
                return None
            self.cur = None  # pas essayé : on passe à la suite
            self.last_t = now - GAP + 2
        if now - self.last_t < GAP:
            return None
        if getattr(s, "blue", False):
            return None
        n = self._next_n(game)
        if n is None:
            return None
        garage = not s.on_track or (s.in_pits and s.speed < 1.0)
        race = getattr(s, "session", "") == "course"
        if race and getattr(s, "game_phase", 0) == 5 and s.on_track:
            if self._green is None:
                self._green = now
        elif not race or not s.on_track:
            self._green = None
        if n in TRACK:
            if not s.on_track or s.in_pits or s.speed < 15:
                return None
            if race and (getattr(s, "game_phase", 0) != 5 or self._green is None or now - self._green < WARMUP_GREEN):
                return None  # pas pendant le départ
            if n == 8 and getattr(s, "best_lap", None) is None and s.laps_done < 1:
                return None  # « où je perds du temps » : il faut un tour complet
        elif n in AFTER:
            if not garage:
                return None
            if not any(self._passed(k) for k in TRACK):
                return None
        self.last_t = now
        self.shown.add(n)
        if STEPS[n][2]:
            self.cur, self.cur_t = n, now
        else:
            self.done.add(n)
        text = _text(n, game)
        if self._next_n(game) is None:  # dernière étape : fin du tuto, la radio reprend normalement
            self.on = False
            text += " " + L("Fin du tuto, je reprends mon travail normal.", "That's the end of the tutorial, back to normal.")
        self.save()
        return text
