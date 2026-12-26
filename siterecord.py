"""
Record de la catégorie sur le site Apex (26/12, idée tirée de MySimRace, validée par Laurent).

Quand ton tour bat le meilleur temps du classement du site Apex pour ce circuit et cette catégorie, l'ingé le dit
en une phrase courte : « Record du site Apex dans ta catégorie ! Tu passes devant Max. »

- Seulement si le compte est relié et que « Envoyer mes records perso au classement » est cochée : ton tour part
  alors vraiment au classement (le record perso réveille le fil d'envoi, siteapex.kick).
- Jamais en course (la radio y reste à l'essentiel), et pas si les chronos sont coupés pour cette séance
  (⚙️ Annonces de l'ingé), pas non plus quand tu améliores ton propre record du site (le record perso est déjà dit).
- Le meilleur temps du site est lu en fond (GET /api/classement), au premier tour valide sur ce circuit, puis toutes
  les 20 minutes au plus : jamais d'attente sur le fil de la radio.
"""

from __future__ import annotations

import threading
import time
from urllib.parse import urlencode

from i18n import L as tr

REFRESH = 1200  # s : relecture du meilleur temps du site pour un même circuit et une même catégorie

_lock = threading.Lock()
_best: dict = {}  # (jeu, circuit, groupe) -> {"ms": int | None, "pseudo": str, "lu": float, "en_cours": bool}


def cle(s) -> tuple[str, str, str] | None:
    """(jeu, circuit, groupe) du classement du site, avec les mêmes règles que les chronos envoyés (siteapex.entry)."""
    import siteapex

    cls = getattr(s, "car_class", "") or "Inconnue"
    model = (getattr(s, "car_model", "") or getattr(s, "car", "") or "").replace(" | ", " ").strip()
    key = f"{getattr(s, 'track', '')} | {cls}" + (f" | {model}" if model and model != cls else "")
    body = siteapex.entry(key, {"lap": 100.0, "car": getattr(s, "car", "")})
    if not body:
        return None
    return body["jeu"], body["circuit"], body["classe"] or body["voiture"]


def _fetch(k: tuple[str, str, str]) -> None:
    import siteapex

    jeu, circuit, groupe = k
    code, res = siteapex._call("GET", "/api/classement?" + urlencode({"jeu": jeu, "circuit": circuit, "groupe": groupe}))
    with _lock:
        cur = _best.setdefault(k, {"ms": None, "pseudo": "", "lu": 0.0})
        cur["en_cours"] = False
        if code != 200 or not res.get("ok"):
            return  # site injoignable : on réessaiera au prochain tour (après REFRESH)
        lignes = res.get("lignes") or []
        top = lignes[0] if res.get("groupe") == groupe and lignes else None
        ms = top.get("temps_ms") if isinstance(top, dict) else None
        cur.update(ms=ms if isinstance(ms, int) else None, pseudo=str((top or {}).get("pseudo") or "")[:40], lu=time.time())


def _refresh(k) -> dict | None:
    """Le meilleur temps connu du site (None si pas encore lu) ; relance une lecture en fond s'il est trop vieux."""
    with _lock:
        cur = _best.get(k)
        if (cur is None or time.time() - cur["lu"] > REFRESH) and not (cur or {}).get("en_cours"):
            cur = _best.setdefault(k, {"ms": None, "pseudo": "", "lu": 0.0})
            cur["en_cours"] = True
            threading.Thread(target=_fetch, args=(k,), daemon=True, name="site-record").start()
        return dict(cur) if cur and cur["lu"] else None


def on_lap(s, lap: float, sectors=None) -> str | None:
    """Tour valide sur le sec (laptimes.LAP_HOOKS). Renvoie la phrase à dire si c'est un record du site, sinon None."""
    import siteapex

    if not lap or not siteapex.linked() or not siteapex.CFG.get("site_tours"):
        return None
    k = cle(s)
    if not k:
        return None
    best = _refresh(k)
    ms = round(float(lap) * 1000)
    if not best or not best.get("ms") or ms >= best["ms"]:
        return None  # pas encore lu, personne sur le site, ou pas plus rapide
    moi = str(siteapex._load().get("pseudo") or "")
    with _lock:
        _best[k].update(ms=ms, pseudo=moi)  # c'est toi le nouveau record : pas d'annonce en double au tour suivant
    avant = best.get("pseudo") or ""
    if (moi and avant == moi) or getattr(s, "session", "") == "course":
        return None
    try:
        import evenements

        evenements.noter("record_site", temps=round(lap, 3))
    except Exception:
        pass
    if avant:
        return tr(
            f"Record du site Apex dans ta catégorie ! Tu passes devant {avant}.", f"Apex site record in your class! You beat {avant}."
        )
    return tr("Record du site Apex dans ta catégorie !", "Apex site record in your class!")
