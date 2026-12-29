"""
Réglages à la voix (29/12, demande de Laurent : « mettre le plus de réglages possible par la voix »).

`parse(t)` reçoit la phrase déjà simplifiée par questions._norm (minuscules, sans accents ni ponctuation) et rend
(réglage, valeur) ou None. Rien n'est appliqué ici : app.py s'en charge (voir APPLY), et répond d'une phrase courte.

Réglages compris :
- conseils_setup / conseils_pilotage / conseils_course : True / False (pilotage : aussi « toujours », en course aussi)
- spotter : True / False ; spotter_son : "voix" / "bips"
- volume : "+" / "-" ; effet_radio : True / False ; bip_bouton : True / False
- bavard : "discret" / "normal" / "bavard" ; ton : "sobre" / "radio" / "chaleureux" / "taquin"
- encourage : "discret" / "normal" / "motivant"
- chrono : True / False ; ecarts : "chaque" / "normal" / "demande" ; trafic : True / False
- bip_freinage : True / False ; stands : "auto" / "demande" / "off"
- overlay : (nom, True / False) ; overlays : True / False (tous)
"""

from __future__ import annotations

import re

APPLY = None  # branché par app.py : fonction(réglage, valeur) -> phrase de confirmation

ON = r"(active|activer|activez|allume|allumer|remets?|remettre|reactive|reactiver|mets?|mettre|affiche|afficher|montre|montrer|ouvre|enable|turn on|switch on|show|bring back|put back)"
OFF = r"(coupe|couper|coupez|desactive|desactiver|desactivez|enleve|enlever|retire|retirer|arrete|arreter|stoppe|eteins|eteindre|cache|cacher|masque|masquer|ferme|fermer|vire|supprime|plus de|plus d|pas de|pas d|sans|stop|disable|turn off|switch off|mute|hide|no more|no)"

# conseils : pas « les conseils » seul (trop vague), toujours avec la catégorie
_SETUP = (
    r"(conseils?|remarques?|infos?) (de |du |sur le |sur les |pour le )?(setup|set up|reglages?|garage)|setup (advice|tips)|setup comments"
)
_DRIVE = r"(conseils?|remarques?|coach(ing)?) (de |du |sur le )?(pilotage|conduite)|coach(ing)?( de pilotage)?|driving (advice|tips|coach)|coach(ing)?"
_RACE = (
    r"(conseils?|remarques?|infos?) (de |sur la |pour la )?(course|strategie|tactique)|race (advice|tips)|strategy (advice|tips)|tactics"
)

OVERLAYS = {
    "carte": r"carte|plan du circuit|map|track map",
    "radar": r"radar",
    "relatif": r"relatif|relative",
    "essence": r"(overlay|affichage|bloc|cadre) (de l |d )?essence|fuel (overlay|box)",
    "pneus": r"(overlay|affichage|bloc|cadre) (des )?pneus|tyres? (overlay|box)|tires? (overlay|box)",
    "classement": r"(overlay|affichage|bloc|cadre) (du )?classement|standings (overlay|box)",
    "delta": r"delta",
    "compteur": r"compteur|dash|tableau de bord",
    "inputs": r"inputs|courbes|pedales|pedals",
    "radio": r"(overlay|affichage|bloc|cadre|texte) (de la )?radio|sous ?titres?|subtitles?",
}


def _r(key: str, val):
    """(réglage, valeur) : une fonction plutôt qu'un couple de textes (l'outil des traductions les prendrait pour du FR/EN)."""
    return key, val


def _act(t: str, what: str) -> bool | None:
    """True si la phrase active `what`, False si elle le coupe, None si elle n'en parle pas."""
    if not re.search(rf"\b({what})\b", t):
        return None
    if re.search(rf"\b{OFF}\b.{{0,30}}\b({what})\b|\b({what})\b.{{0,12}}\b(off|coupes?|desactives?|non)\b", t):
        return False
    if re.search(rf"\b{ON}\b.{{0,30}}\b({what})\b|\b({what})\b.{{0,12}}\b(on|actives?|oui)\b", t):
        return True
    return None


def parse(t: str):
    t = " " + (t or "").strip() + " "
    if len(t) > 90 or re.search(r"\b(pourquoi|combien|comment|quel|quelle|est ce que|why|how|what)\b", t):
        return None  # une question, pas un ordre

    # --- les trois catégories de conseils
    for key, pat in (("conseils_setup", _SETUP), ("conseils_course", _RACE), ("conseils_pilotage", _DRIVE)):
        v = _act(t, pat)
        if v is not None:
            if (
                key == "conseils_pilotage"
                and v
                and re.search(r"\b(aussi en course|meme en course|en course aussi|toujours|also in races?|always)\b", t)
            ):
                return key, "toujours"
            return key, v

    # --- spotter
    if re.search(r"\bspott?er\b", t):
        if re.search(r"\b(bips?|beeps?|bip bip)\b", t):
            return _r("spotter_son", "bips")
        if re.search(r"\b(voix|parle|mots?|voice|words?)\b", t):
            return _r("spotter_son", "voix")
        v = _act(t, r"spott?er")
        if v is not None:
            return "spotter", v

    # --- volume
    if re.search(
        r"\b(plus fort|parle plus fort|monte (le son|le volume|la radio)|augmente (le son|le volume)|louder|volume up|turn it up)\b", t
    ):
        return _r("volume", "+")
    if re.search(
        r"\b(moins fort|parle moins fort|baisse (le son|le volume|la radio)|diminue (le son|le volume)|quieter|volume down|turn it down)\b",
        t,
    ):
        return _r("volume", "-")

    # --- son de la radio
    v = _act(t, r"effet radio|son radio|filtre radio|radio effect")
    if v is not None:
        return "effet_radio", v
    v = _act(t, r"bip (du |de )?(bouton|radio)|bip quand j appuie|radio beep|button beep")
    if v is not None:
        return "bip_bouton", v
    v = _act(t, r"bips? (au |de |du )?(point de )?freinage|bip de freinage|brake (point )?beep|braking beep")
    if v is not None:
        return "bip_freinage", v

    # --- ce qu'il dit de lui-même
    if re.search(r"\b(parle moins|sois discret|sois plus discret|mode discret|moins bavard|talk less|be quiet(er)?|less chatty)\b", t):
        return _r("bavard", "discret")
    if re.search(r"\b(parle plus|sois bavard|mode bavard|plus bavard|talk more|more chatty|be chatty)\b", t):
        return _r("bavard", "bavard")
    if re.search(r"\b(parle normalement|mode normal|bavardage normal|talk normally|normal mode)\b", t):
        return _r("bavard", "normal")

    # --- personnalité
    for tone, pat in (
        ["sobre", r"sobre|serieux|serieuse|strict|sober|serious"],
        ["chaleureux", r"chaleureux|chaleureuse|sympa|gentil|gentille|warm|friendly"],
        ["taquin", r"taquin|taquine|drole|rigolo|marrant|blagueur|cheeky|funny|joker"],
        ["radio", r"pro|professionnel|professionnelle|normal|classique|professional"],
    ):
        if re.search(rf"\b(sois|soit|deviens|passe en|mode|ton|personnalite|be|become|switch to)\b.{{0,15}}\b({pat})\b", t):
            return "ton", tone

    # --- encouragements
    if re.search(r"\b(encourage moi|encourage plus|plus d encouragements|motive moi|motivant|more encouragement|cheer me)\b", t):
        return _r("encourage", "motivant")
    v = _act(t, r"encouragements?|felicitations|encouragement|compliments?")
    if v is not None:
        return "encourage", "normal" if v else "discret"

    # --- annonces
    v = _act(t, r"chronos?|temps au tour|temps du tour|secteurs|lap times?|sectors")
    if v is not None:
        return "chrono", v
    if re.search(r"\becarts?\b.{0,20}\b(chaque tour|a chaque tour|tous les tours)\b|\bgaps? every lap\b", t):
        return _r("ecarts", "chaque")
    v = _act(t, r"ecarts?|gaps?")
    if v is not None:
        return "ecarts", "normal" if v else "demande"
    v = _act(t, r"trafic|voitures lentes|voitures plus lentes|traffic|slower cars")
    if v is not None:
        return "trafic", v

    # --- menu des stands
    if re.search(r"\b(menu des stands?|menu du stand|menu stands?|pit menu)\b", t):
        if re.search(r"\b(auto|automatique|tout seul|automatic)\b", t):
            return _r("stands", "auto")
        if re.search(r"\b(a la demande|quand je (te )?demande|on request|when i ask)\b", t):
            return _r("stands", "demande")
        v = _act(t, r"menu des stands?|menu du stand|menu stands?|pit menu")
        if v is not None:
            return "stands", "auto" if v else "off"

    # --- overlays
    v = _act(t, r"overlays|tous les overlays|all overlays|affichages")
    if v is not None and not re.search(r"\b(overlay|affichage|bloc|cadre) (de|du|des|d)\b", t):
        return "overlays", v
    for name, pat in OVERLAYS.items():
        v = _act(t, pat)
        if v is not None:
            return "overlay", (name, v)
    return None


def apply(t: str) -> str | None:
    """La phrase est un réglage : on l'applique (par app.py) et on rend la confirmation ; sinon None."""
    from i18n import L

    got = parse(t)
    if not got:
        return None
    out = None
    try:
        out = APPLY(*got) if APPLY is not None else None
    except Exception as e:  # un réglage qui échoue ne doit pas couper la radio
        print(f"  [réglage à la voix] {got} : {e!r}")
    return out or L("Je ne peux pas changer ce réglage pour l'instant.", "I can't change that setting right now.")
