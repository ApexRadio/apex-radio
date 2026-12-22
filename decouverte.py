"""
Mode découverte : Apex présente chaque fonction une seule fois, au moment où elle sert (document validé par Laurent
le 18/12, « Apex Radio — Mode découverte et dialogues »).

- 20 étapes : 4 au garage, 7 en essais, 3 en course, 6 après les séances.
- Une étape = une phrase courte, parfois « essaie : dis … ». Si le pilote essaie dans les 30 s : « Parfait, c'est ça ! ».
- Au calme seulement : une étape au plus toutes les 3 minutes en piste (une par minute hors ligne contre l'IA ou au
  garage), jamais pendant que la radio parle, sous drapeau jaune ou bleu. Rien en course sauf les étapes 12 à 14.
- Pas de redite : une fonction déjà utilisée (question posée, page ouverte) saute son étape.
- Le pilote garde la main : « qu'est-ce que tu sais faire ? », « arrête / reprends / recommence le tuto ».
- Nouvelle installation : activé d'office. Joueur actuel : proposé une fois (« Tu veux que je te montre les nouveautés ? »).

L'état est gardé dans Documents\\Apex Radio\\decouverte.json.
"""

from __future__ import annotations

import json
import re
import time
import unicodedata
from pathlib import Path

from i18n import L

TRY_WINDOW = 30.0  # s : le pilote essaie la phrase proposée -> « Parfait, c'est ça ! »
GAP_TRACK = 180.0  # s entre deux étapes en piste
GAP_FAST = 60.0  # s au garage, ou en piste hors ligne contre l'IA
OFFER_WINDOW = 60.0  # s pour répondre oui / non à la proposition
WARM = 60.0  # °C : pneus « chauds » pour l'étape 6
TOTAL = 20


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", (t or "").lower().replace("’", "'"))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


# ce que le pilote dit qui « coche » une étape (même s'il ne l'a jamais entendue : pas de redite)
INTENTS = {
    1: r"radio check|tu m'entends|m'entends tu|can you hear|hear me",
    2: r"meteo|pluie|pleuv|weather|\brain\b",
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
            "Tes pneus sont chauds. Tu peux me demander « comment sont mes pneus ».",
            'Your tyres are warm. You can ask me "how are my tyres".',
        ),
        True,
    ),
    7: (
        "essais",
        lambda: L(
            "Ça, c'est le spotter. Tu préfères des bips ? Change-le dans les Réglages, Annonces.",
            "That was the spotter. Prefer beeps? Change it in Settings, Calls.",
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
            "Ces conseils, je ne les donne qu'en essais. En course, je me tais.",
            "I only give these tips in practice. In the race, I keep quiet.",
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
            "C'est la course, je reste discret. Pour un point complet, dis « fais-moi le point ».",
            "It's the race, I'll keep it short. For a full update, say \"give me an update\".",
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
            "Ton débrief est prêt sur le tableau de bord, page Débrief : chronos, essence et pneus.",
            "Your debrief is ready on the dashboard, Debrief page: lap times, fuel and tyres.",
        ),
        True,
    ),
    16: (
        "apres",
        lambda: L(
            "Tu peux te comparer à un autre pilote : page Comparer, en important son tour.",
            "You can compare yourself with another driver: Compare page, by importing their lap.",
        ),
        True,
    ),
    17: (
        "apres",
        lambda: L(
            "J'ai des conseils de réglage pour toi : page Atelier setup. Je ne touche jamais à tes setups.",
            "I have setup tips for you: Setup workshop page. I never touch your setups.",
        ),
        True,
    ),
    18: (
        "apres",
        lambda: L(
            "Je peux afficher des infos par-dessus le jeu, et dans OBS : Réglages, Overlays.",
            "I can show info on top of the game, and in OBS: Settings, Overlays.",
        ),
        True,
    ),
    19: (
        "apres",
        lambda: L(
            "Pour une endurance à plusieurs, prépare tes relais dans la page Relais.",
            "For a team endurance race, plan your stints on the Stints page.",
        ),
        True,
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
        first = not st
        self.on = bool(st.get("on", new_install))
        self.done: set[int] = set(st.get("done", []))
        self.shown: set[int] = set(st.get("shown", []))  # étapes déjà dites (pas répétées toutes seules)
        self.sessions = int(st.get("sessions", 0))  # séances finies (étapes 15, 16, 18)
        self.long_race = bool(st.get("long_race", False))
        # joueur actuel (pas une nouvelle installation) : on lui propose une fois
        self.offer = st.get("offer", "todo" if first and not new_install else "done")
        self.last_t = -1e9
        self.asked: dict[int, float] = {}  # étape -> heure où on a proposé d'essayer
        self.offer_t = None
        self.spot_seen = False
        self.tip_seen = False
        self._sess_key = None
        self._sess_laps = 0
        self._race_start = None
        if first:
            self.save()

    # ------------------------------------------------------------ état
    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(
                json.dumps(
                    {
                        "on": self.on,
                        "done": sorted(self.done),
                        "shown": sorted(self.shown),
                        "sessions": self.sessions,
                        "long_race": self.long_race,
                        "offer": self.offer,
                    }
                ),
                encoding="utf-8",
            )
        except Exception:
            pass

    def info(self) -> dict:
        """Pour la carte « Découvertes » du tableau de bord."""
        steps = []
        for n in range(1, TOTAL + 1):
            steps.append({"n": n, "done": n in self.done, "text": _text(n)})
        return {"on": self.on, "done": len(self.done), "total": TOTAL, "steps": steps}

    def _check(self, n: int) -> None:
        if n not in self.done:
            self.done.add(n)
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
        # proposition aux joueurs actuels : oui / non
        if self.offer == "pending" and self.offer_t is not None and now - self.offer_t < OFFER_WINDOW:
            if re.search(r"^\W*(oui|ouais|vas.?y|d'accord|ok|yes|yeah|sure|go)\b", t):
                self.offer, self.on = "done", True
                self.last_t = now - GAP_FAST + 5  # première étape très vite
                self.save()
                return L(
                    "Super, c'est parti. Je te montre tout au fur et à mesure.", "Great, let's go. I'll show you everything as we go."
                ), ""
            if re.search(r"^\W*(non|no|nope|pas maintenant|plus tard|later)\b", t):
                self.offer, self.on = "done", False
                self.save()
                return L(
                    "D'accord. Si tu changes d'avis, dis « qu'est-ce que tu sais faire ».",
                    'OK. If you change your mind, say "what can you do".',
                ), ""
        # commandes du tuto
        if re.search(r"(arrete|stop|coupe).{0,12}(tuto|decouverte|tutorial)", t):
            self.on, self.offer = False, "done"
            self.save()
            return L("D'accord, je ne te présente plus rien.", "OK, I won't introduce anything else."), ""
        if re.search(r"(recommence|reset|restart|redemarre).{0,12}(tuto|decouverte|tutorial)", t):
            self.done, self.shown, self.sessions, self.long_race = set(), set(), 0, False
            self.on, self.offer = True, "done"
            self.save()
            return L("C'est reparti de zéro, je te remontre tout.", "Starting over, I'll show you everything again."), ""
        if re.search(r"(reprends|resume|relance|continue).{0,12}(tuto|decouverte|tutorial)", t):
            self.on, self.offer = True, "done"
            self.save()
            return L("D'accord, je reprends là où on s'était arrêtés.", "OK, picking up where we left off."), ""
        if re.search(r"qu'?est.?ce que tu sais faire|que sais.?tu faire|tu sais faire quoi|what can you do|what do you do", t):
            nxt = [n for n in range(1, TOTAL) if n not in self.done]
            if not nxt:
                return _text(20), ""
            n = next((k for k in nxt if STEPS[k][2]), nxt[0])  # de préférence une étape à essayer
            self.shown.add(n)
            self.asked[n] = now
            self.save()
            return _text(n), ""
        # une fonction utilisée : on coche (et on félicite si on venait de la proposer)
        prefix = ""
        for n, pat in INTENTS.items():
            if re.search(pat, t):
                fresh = n not in self.done and now - self.asked.get(n, -1e9) < TRY_WINDOW
                self._check(n)
                if fresh and self.on:
                    prefix = L("Parfait, c'est ça ! ", "Perfect, that's it! ")
                    if n == 1:  # radio check réussi : on enchaîne avec l'étape 2, comme prévu
                        self.last_t = now - GAP_FAST + 3
        return None, prefix

    # ------------------------------------------------------------ ce qu'Apex propose
    def _sessions(self, s) -> None:
        """Compte les séances roulées (fin de séance ou retour au garage après quelques tours)."""
        key = (getattr(s, "track", ""), getattr(s, "session_code", 0), getattr(s, "session", ""))
        if s.on_track and s.track:
            if key != self._sess_key:
                self._sess_key, self._sess_laps = key, 0
                self._race_start = None
            self._sess_laps = max(self._sess_laps, s.laps_done)
            if s.session == "course" and s.game_phase == 5 and self._race_start is None:
                self._race_start = s.elapsed
            if s.session == "course" and self._race_start is not None and s.elapsed - self._race_start > 3600:
                if not self.long_race:
                    self.long_race = True
                    self.save()
        elif self._sess_key is not None:
            if self._sess_laps >= 1:
                self.sessions += 1
                self.save()
            self._sess_key, self._sess_laps = None, 0

    def tick(self, s, now: float | None = None, quiet: bool = True, plan=None, issues: bool = False, overlays: bool = False) -> str | None:
        """Appelée à chaque lecture du jeu. Renvoie la phrase à dire, ou None."""
        now = time.monotonic() if now is None else now
        try:
            self._sessions(s)
        except Exception:
            pass
        if overlays:
            self.page("overlay")
        if not getattr(s, "connected", False):
            return None
        import i18n

        if i18n.LANG not in ("fr", "en"):
            return None  # les phrases à essayer ne sont reconnues qu'en français et en anglais pour l'instant
        garage = not s.on_track or (s.in_pits and s.speed < 1.0)
        if self.offer == "todo" and garage and (self.offer_t is None or now - self.offer_t > 600):
            self.offer, self.offer_t = "pending", now
            self.save()
            return L(
                "J'ai plein de nouveautés. Tu veux que je te les montre au fur et à mesure ? Dis « oui » ou « non ».",
                'I have lots of new things. Want me to show them to you as we go? Say "yes" or "no".',
            )
        if self.offer == "pending" and self.offer_t is not None and now - self.offer_t > OFFER_WINDOW:
            # pas de réponse (22/12 : Laurent n'entendait pas la voix) : on reposera la question une fois, au garage suivant
            self.offer_tries = getattr(self, "offer_tries", 0) + 1
            self.offer = "todo" if self.offer_tries < 2 else "done"
            self.save()
            return None
        if not self.on or not quiet:
            return None
        if getattr(s, "yellow", False) or getattr(s, "blue", False) or getattr(s, "yellow_sectors", None):
            return None
        offline = getattr(s, "offline", None) is True
        gap = GAP_FAST if (garage or offline) else GAP_TRACK
        if now - self.last_t < gap:
            return None
        n = self._next(s, garage, plan, issues)
        if n is None:
            return None
        self.last_t = now
        self.shown.add(n)
        if STEPS[n][2]:
            self.asked[n] = now
        else:
            self.done.add(n)  # information seulement : cochée une fois dite
        if n == 20:
            self.done.add(20)
        self.save()
        return _text(n, getattr(s, "game", "lmu"))

    def _ready(self, n: int) -> bool:
        return n not in self.done and n not in self.shown

    def _next(self, s, garage: bool, plan, issues: bool) -> int | None:
        sess = getattr(s, "session", "")
        race = sess == "course"
        if garage and not race:
            for n in (1, 2, 3, 4):
                if self._ready(n):
                    if n == 2 and 1 not in self.done and 1 in self.shown:
                        return None  # on attend le radio check avant la suite
                    return n
            after = [
                (15, self.sessions >= 1),
                (16, self.sessions >= 2),
                (17, issues and getattr(s, "game", "lmu") == "lmu"),
                (18, self.sessions >= 3),
                (19, self.long_race),
            ]
            for n, ok in after:
                if ok and self._ready(n):
                    return n
            if all(k in self.done or k in self.shown for k in range(1, TOTAL)) and self._ready(20):
                return 20
            return None
        if race:
            if 0 < getattr(s, "game_phase", 0) < 5 and self._ready(12):
                return 12
            if not s.on_track or s.in_pits or s.game_phase != 5:
                return None
            ga, gb = getattr(s, "gap_class_ahead", None), getattr(s, "gap_class_behind", None)
            calm = (ga is None or ga > 1.5) and (gb is None or gb > 1.5)
            if not calm:
                return None  # jamais pendant une bataille
            if s.laps_done >= 3 and self._ready(13):
                return 13
            lub = getattr(plan, "laps_until_box", None) if plan is not None else None
            if lub is not None and lub <= 2 and self._ready(14):
                return 14
            return None
        # essais / qualif / warm-up, en piste
        if not s.on_track or s.in_pits or s.speed < 15:
            return None
        temps = [x for x in (getattr(s, "tyre_temp", None) or []) if x]
        cands = [
            (5, s.laps_done >= 2),
            (6, len(temps) == 4 and min(temps) >= WARM),
            (7, self.spot_seen),
            (8, getattr(s, "best_lap", None) is not None),
            (9, self.tip_seen),
            (10, s.laps_done >= 5),
            (11, s.laps_done >= 8),
        ]
        for n, ok in cands:
            if ok and self._ready(n):
                return n
        return None
