"""
Carte du circuit dessinée dans une vraie fenêtre Windows transparente pixel par pixel (29/12/2026).

La carte en vue web (ui/ov.html) laissait toujours un carré sombre autour du circuit : WebView2 ne respecte pas la
couleur clé de Windows (5 essais sur les captures de Laurent). Ici, pas de vue web : l'image de la carte est dessinée
avec Pillow et envoyée à Windows avec sa transparence (UpdateLayeredWindow, comme les logiciels d'overlays). Autour du
tracé, on voit le jeu.

En « mode déplacer » : léger fond et pointillés pour l'attraper à la souris, molette pour agrandir / réduire.
Windows seulement ; les grosses bibliothèques (Pillow, numpy) ne sont importées qu'à l'usage.
"""

from __future__ import annotations

import threading
import time

ACC = {"bleu": "#22d3ee", "violet": "#a78bfa", "orange": "#f97316", "vert": "#4ade80", "rouge": "#ef4444", "jaune": "#facc15"}
DALTO = {"#4ade80": "#38bdf8", "#ef4444": "#ff8c1a", "#f59e0b": "#f0e442"}


def rgb(hexcol: str, a: int = 255) -> tuple:
    h = hexcol.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a


def class_color(cls: str, dalto: bool = False) -> str:
    """Mêmes couleurs que la carte de la page (ov.html)."""
    c = (cls or "").lower()
    col = "#ef4444" if "hyper" in c else "#3b82f6" if ("p2" in c or "lmp" in c) else "#f59e0b" if "gt" in c else "#9a9a9a"
    return DALTO.get(col, col) if dalto else col


def box(points: list) -> dict | None:
    """Cadrage du circuit dans un carré de 300 (comme ov.html : 270 de large, centré)."""
    pts = [p for p in points or [] if p]
    if len(pts) < 10:
        return None
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
    k = 270 / max(x1 - x0, z1 - z0, 1)
    return {"x0": x0, "z1": z1, "k": k, "ox": (300 - (x1 - x0) * k) / 2, "oy": (300 - (z1 - z0) * k) / 2}


def proj(b: dict, x: float, z: float, s: float) -> tuple:
    """Coordonnées du jeu -> pixels de l'image (s = taille / 300)."""
    return ((x - b["x0"]) * b["k"] + b["ox"]) * s, ((b["z1"] - z) * b["k"] + b["oy"]) * s


def move_frame(d, S: int, up: int) -> None:
    """Mode déplacer : de quoi l'attraper à la souris (sans pixel visible, Windows laisse passer le clic)."""
    d.rectangle([0, 0, S - 1, S - 1], fill=(8, 18, 30, 110))
    step = 10 * up
    for i in range(0, S, step * 2):
        for seg in (
            [(i, 0), (min(i + step, S - 1), 0)],
            [(i, S - 1), (min(i + step, S - 1), S - 1)],
            [(0, i), (0, min(i + step, S - 1))],
            [(S - 1, i), (S - 1, min(i + step, S - 1))],
        ):
            d.line(seg, fill=rgb("#22d3ee"), width=2 * up)


_FONTS: dict = {}


def font(px: float):
    """Police grasse pour les positions du radar (Arial gras sous Windows)."""
    from PIL import ImageFont

    px = max(6, int(px))
    if px not in _FONTS:
        f = None
        for name in ("arialbd.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf"):
            try:
                f = ImageFont.truetype(name, px)
                break
            except Exception:
                continue
        if f is None:
            try:
                f = ImageFont.load_default(px)
            except Exception:
                f = ImageFont.load_default()
        _FONTS[px] = f
    return _FONTS[px]


def render_radar(data: dict, size: int, moving: bool):
    """Radar (mêmes formes et couleurs que ov.html) : un disque, tes voisins à l'échelle, rien autour du disque."""
    import math

    from PIL import Image, ImageDraw

    up = 2
    S = size * up
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if moving:
        move_frame(d, S, up)
    sc = S / 260.0  # le dessin de la page fait 260 de large, centré
    cx = cy = S / 2
    R = data.get("radar") or {"cars": [], "live": False, "rng": 30}
    rc = data.get("rcfg") or {}
    dalto = bool(data.get("dalto"))
    acc = data.get("acc") or "#22d3ee"
    pink = "#ff3da5"
    rng = R.get("rng") or 30
    k = 118 / rng * sc  # pixels par mètre
    Lc, Wc = 4.8 * k, 2.0 * k

    def circ(r, **kw):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], **kw)

    circ(126 * sc, fill=(13, 17, 23, 215), outline=rgb(acc, 90), width=up)
    for m in range(10, int(rng) + 1, 10):
        circ(m * k, outline=rgb(acc, 77 if m == rng else 38), width=up)
    d.line([(cx, cy - 126 * sc), (cx, cy + 126 * sc)], fill=rgb(acc, 26), width=up)
    d.line([(cx - 126 * sc, cy), (cx + 126 * sc, cy)], fill=rgb(acc, 26), width=up)

    def rot(px, py, a):  # rotation dans le repère de la voiture (sens horaire, y vers le bas comme en SVG)
        t = math.radians(a)
        return px * math.cos(t) - py * math.sin(t), px * math.sin(t) + py * math.cos(t)

    def car(x, y, a, fill, op=1.0, label=None, fast=False):
        ox, oy = cx + x * k, cy - y * k
        al = int(255 * op)
        pts = [rot(px, py, a) for px, py in ((-Wc / 2, -Lc / 2), (Wc / 2, -Lc / 2), (Wc / 2, Lc / 2), (-Wc / 2, Lc / 2))]
        d.polygon([(ox + px, oy + py) for px, py in pts], fill=rgb(fill, al), outline=(5, 5, 5, int(153 * op)))
        if label:
            d.text((ox, oy + 0.45 * k), str(label), fill=(5, 5, 5, al), font=font(max(9 * sc, 1.4 * k)), anchor="ms")
        if fast:
            ch = [rot(px, py, a) for px, py in ((-0.9 * k, -Lc / 2 - 0.9 * k), (0, -Lc / 2 - 2 * k), (0.9 * k, -Lc / 2 - 0.9 * k))]
            d.line([(ox + px, oy + py) for px, py in ch], fill=rgb(pink, al), width=max(2, round(2.5 * sc)), joint="curve")

    for side, sx in (("left", -1), ("right", 1)):  # à hauteur de ta voiture : barre rose (pâle = proche, vive = collée)
        lv = R.get(side) or 0
        if lv:
            bw = max(4 * sc, 0.8 * k)
            bx = cx + sx * 4.6 * k - (bw if sx < 0 else 0)
            d.rounded_rectangle([bx, cy - 0.75 * Lc, bx + bw, cy + 0.75 * Lc], radius=bw / 2, fill=rgb(pink, 255 if lv > 1 else 115))
    for c in R.get("cars") or []:
        dist = math.hypot(c.get("x", 0), c.get("y", 0))
        op = max(0.0, min(1.0, (rng + 3 - dist) / (rng * 0.2 + 3)))  # fondu au bord
        if op <= 0:
            continue
        lvl = c.get("lvl") or 0
        if lvl > 1:
            fill = pink
        elif rc.get("colors") == "danger":
            fill = "#c77aa0" if lvl else "#6b7280"
        else:
            fill = class_color(c.get("cls", ""), dalto)
        lab = c.get("cp") if rc.get("label") != "none" else None
        car(c.get("x", 0), c.get("y", 0), c.get("a", 0), fill, op, lab, bool(c.get("fast")))
    car(0, 0, 0, acc)
    if not R.get("live"):
        txt = "Radar: on track" if data.get("lang") == "en" else "Radar : en piste"
        d.text((cx, cy + Lc / 2 + 22 * sc), txt, fill=(138, 138, 138, 255), font=font(12 * sc), anchor="mm")
    return img.resize((size, size), Image.LANCZOS)


def render_track(data: dict, size: int, moving: bool):
    """Image RGBA du tracé (sans les voitures) : dessinée une fois, gardée tant que rien ne change."""
    from PIL import Image, ImageDraw

    up = 2  # dessin en double taille puis réduit : bords lisses
    S = size * up
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size / 300.0
    if moving:
        move_frame(d, S, up)
    b = box(data.get("points"))
    if b:
        pts = [p for p in data["points"] if p]
        line = [proj(b, p[0], p[1], s * up) for p in pts]
        line.append(line[0])
        d.line(line, fill=(5, 5, 5, 115), width=max(2, round(5 * s * up)), joint="curve")
        ysec = set(data.get("ysec") or [])
        if ysec:  # secteurs sous drapeau jaune
            for i, p in enumerate(pts):
                q = pts[(i + 1) % len(pts)]
                if len(p) > 2 and p[2] is not None and p[2] + 1 in ysec:
                    d.line([proj(b, p[0], p[1], s * up), proj(b, q[0], q[1], s * up)], fill=rgb("#FFD60A"), width=max(2, round(6 * s * up)))
        d.line(line, fill=(230, 237, 242, 255), width=max(1, round(2.5 * s * up)), joint="curve")
        r = 4 * s * up
        for i, p in enumerate(pts):  # un rond à chaque changement de secteur
            q = pts[(i + 1) % len(pts)]
            if len(p) > 2 and len(q) > 2 and p[2] is not None and q[2] is not None and q[2] != p[2]:
                x, y = proj(b, q[0], q[1], s * up)
                d.ellipse([x - r, y - r, x + r, y + r], fill=(208, 208, 208, 255), outline=(5, 5, 5, 255), width=up)
    return img.resize((size, size), Image.LANCZOS)


def draw_cars(img, cars: list, size: int, acc: str):
    """Les voitures sur une copie du tracé (à chaque image, en taille réelle : peu de calcul pour le jeu)."""
    from PIL import ImageDraw

    out = img.copy()
    d = ImageDraw.Draw(out)
    s = size / 300.0
    a = rgb(acc or "#22d3ee")
    for x, y, col, me in sorted(cars, key=lambda c: c[3]):
        if me:
            rr = 7 * s
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, 255, 255, 255), outline=a, width=max(1, round(3 * s)))
        else:
            rr = 4.5 * s
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=rgb(col))
    return out


def premultiplied_bgra(img) -> bytes:
    """Ce que Windows attend pour une fenêtre transparente pixel par pixel."""
    import numpy as np

    a = np.asarray(img, dtype=np.uint16)
    al = a[..., 3:4]
    out = np.empty(a.shape, dtype=np.uint8)
    out[..., 0] = a[..., 2] * al[..., 0] // 255
    out[..., 1] = a[..., 1] * al[..., 0] // 255
    out[..., 2] = a[..., 0] * al[..., 0] // 255
    out[..., 3] = al[..., 0]
    return out.tobytes()


class NativeMap:
    """Une fenêtre transparente pixel par pixel : la carte (kind « carte ») ou le radar (kind « radar »)."""

    TIMER_MS = 50  # 20 images/s
    DATA_EVERY = 0.2  # carte : le jeu donne les positions 5 fois/s, on glisse entre deux positions

    def __init__(self, mgr, x: int, y: int, size: int, kind: str = "carte") -> None:
        self.mgr = mgr
        self.kind = kind
        if kind == "radar":
            self.DATA_EVERY = 0.05  # le radar suit ses voisins de près : pas de glissement, des données fraîches
        self.size = int(size)
        self.moving = False
        self.alpha = 1.0
        self.dpi = 1.0  # zoom de Windows (125 %, 150 %…) : comme les autres overlays (pywebview), la taille le suit
        self.hwnd = None
        self._x, self._y = int(x), int(y)
        self._ready = threading.Event()
        self._data: dict = {}
        self._t_data = 0.0
        self._from: list = []
        self._to: list = []
        self._t0 = 0.0
        self._last_key = None
        threading.Thread(target=self._run, daemon=True, name=f"{kind}-native").start()
        self._ready.wait(5)

    # ------------------------------------------------------------ données
    def _refresh(self) -> None:
        now = time.monotonic()
        if now - self._t_data < self.DATA_EVERY:
            return
        self._t_data = now
        src = getattr(self.mgr, "native_src", None)
        if not src:
            return
        try:
            d = src() or {}
        except Exception:
            return
        dalto = bool(d.get("dalto"))
        acc = ACC.get(d.get("accent") or "bleu", "#22d3ee")
        d["acc"] = DALTO.get(acc, acc) if dalto else acc
        self._data = d
        if self.kind != "carte":
            return
        b = box(d.get("points"))
        s = self.px() / 300.0
        to = []
        if b:
            for c in d.get("cars") or []:
                if c.get("pits"):
                    continue
                x, y = proj(b, c.get("x", 0.0), c.get("z", 0.0), s)
                to.append((x, y, class_color(c.get("cls", ""), dalto), bool(c.get("me"))))
        self._from = self._cars_now()
        self._to = to
        self._t0 = now

    def px(self) -> int:
        """Taille réelle à l'écran, en pixels."""
        return max(40, round(self.size * self.dpi))

    def _cars_now(self) -> list:
        if not self._to:
            return []
        k = min(1.0, (time.monotonic() - self._t0) / self.DATA_EVERY)
        if len(self._from) != len(self._to):
            return list(self._to)
        return [(f[0] + (t[0] - f[0]) * k, f[1] + (t[1] - f[1]) * k, t[2], t[3]) for f, t in zip(self._from, self._to)]

    # ------------------------------------------------------------ fenêtre Windows
    def _run(self) -> None:
        import ctypes
        from ctypes import wintypes

        u = ctypes.WinDLL("user32", use_last_error=True)  # instances à part : on ne touche pas aux réglages de ctypes.windll
        g = ctypes.WinDLL("gdi32", use_last_error=True)
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        vp = ctypes.c_void_p
        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, vp, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

        class WNDCLASSW(ctypes.Structure):
            _fields_ = [
                ("style", wintypes.UINT),
                ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int),
                ("hInstance", vp),
                ("hIcon", vp),
                ("hCursor", vp),
                ("hbrBackground", vp),
                ("lpszMenuName", wintypes.LPCWSTR),
                ("lpszClassName", wintypes.LPCWSTR),
            ]

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", wintypes.DWORD),
                ("biWidth", ctypes.c_long),
                ("biHeight", ctypes.c_long),
                ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", ctypes.c_long),
                ("biYPelsPerMeter", ctypes.c_long),
                ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD),
            ]

        class BLENDFUNCTION(ctypes.Structure):
            _fields_ = [("op", ctypes.c_ubyte), ("flags", ctypes.c_ubyte), ("alpha", ctypes.c_ubyte), ("fmt", ctypes.c_ubyte)]

        u.DefWindowProcW.argtypes = [vp, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u.DefWindowProcW.restype = LRESULT
        u.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD] + [ctypes.c_int] * 4 + [vp] * 4
        u.CreateWindowExW.restype = vp
        u.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
        u.LoadCursorW.argtypes = [vp, vp]
        u.LoadCursorW.restype = vp
        u.SetTimer.argtypes = [vp, ctypes.c_size_t, wintypes.UINT, vp]
        u.SendMessageW.argtypes = [vp, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u.PostMessageW.argtypes = [vp, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u.GetDC.argtypes = [vp]
        u.GetDC.restype = vp
        u.ReleaseDC.argtypes = [vp, vp]
        u.UpdateLayeredWindow.argtypes = [vp, vp, vp, vp, vp, vp, wintypes.DWORD, vp, wintypes.DWORD]
        u.GetMessageW.argtypes = [vp, vp, wintypes.UINT, wintypes.UINT]
        u.TranslateMessage.argtypes = [vp]
        u.DispatchMessageW.argtypes = [vp]
        g.CreateCompatibleDC.argtypes = [vp]
        g.CreateCompatibleDC.restype = vp
        g.CreateDIBSection.argtypes = [vp, vp, wintypes.UINT, ctypes.POINTER(vp), vp, wintypes.DWORD]
        g.CreateDIBSection.restype = vp
        g.SelectObject.argtypes = [vp, vp]
        g.SelectObject.restype = vp
        g.DeleteObject.argtypes = [vp]
        g.DeleteDC.argtypes = [vp]
        k32.GetModuleHandleW.argtypes = [vp]
        k32.GetModuleHandleW.restype = vp

        dib = {"size": 0, "dc": None, "bmp": None, "old": None, "bits": vp()}

        def push(img) -> None:
            S = img.size[0]
            if dib["size"] != S:
                if dib["bmp"]:
                    g.SelectObject(dib["dc"], dib["old"])
                    g.DeleteObject(dib["bmp"])
                    g.DeleteDC(dib["dc"])
                bmi = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), S, -S, 1, 32, 0, 0, 0, 0, 0, 0)
                dib["dc"] = g.CreateCompatibleDC(None)
                dib["bits"] = vp()
                dib["bmp"] = g.CreateDIBSection(dib["dc"], ctypes.byref(bmi), 0, ctypes.byref(dib["bits"]), None, 0)
                dib["old"] = g.SelectObject(dib["dc"], dib["bmp"])
                dib["size"] = S
            raw = premultiplied_bgra(img)
            ctypes.memmove(dib["bits"], raw, len(raw))
            screen = u.GetDC(None)
            size = wintypes.SIZE(S, S)
            src = wintypes.POINT(0, 0)
            blend = BLENDFUNCTION(0, 0, max(1, min(255, int(255 * self.alpha))), 1)  # AC_SRC_OVER, AC_SRC_ALPHA
            u.UpdateLayeredWindow(self.hwnd, screen, None, ctypes.byref(size), dib["dc"], ctypes.byref(src), 0, ctypes.byref(blend), 2)
            u.ReleaseDC(None, screen)

        track = {"key": None, "img": None}

        u.IsWindowVisible.argtypes = [vp]

        def frame() -> None:
            if self.hwnd and not u.IsWindowVisible(self.hwnd):
                self._last_key = None  # cachée (garage, radar sans voisin) : rien à calculer, on redessine en revenant
                return
            self._refresh()
            d = self._data
            if self.kind == "radar":
                key = (self.px(), self.moving, round(self.alpha, 2), d.get("acc"), str(d.get("radar")), str(d.get("rcfg")))
                if key != self._last_key:
                    self._last_key = key
                    push(render_radar(d, self.px(), self.moving))
                return
            pts = d.get("points") or []
            S = self.px()
            tkey = (S, self.moving, len(pts), str(pts[:3]), str(pts[-3:]), tuple(d.get("ysec") or []))
            if tkey != track["key"]:
                track["key"], track["img"] = tkey, render_track(d, S, self.moving)
            cars = self._cars_now()
            key = (tkey, round(self.alpha, 2), d.get("acc"), tuple((round(c[0], 1), round(c[1], 1), c[2]) for c in cars))
            if key == self._last_key:
                return
            self._last_key = key
            push(draw_cars(track["img"], cars, S, d.get("acc")))

        def proc(hwnd, msg, wp, lp):
            try:
                if msg == 0x0113:  # WM_TIMER
                    frame()
                    return 0
                if msg == 0x0021:  # WM_MOUSEACTIVATE : ne jamais prendre le focus au jeu
                    return 3  # MA_NOACTIVATE
                if msg == 0x0201 and self.moving:  # clic gauche : on déplace la fenêtre comme par sa barre de titre
                    u.ReleaseCapture()
                    u.SendMessageW(hwnd, 0x00A1, 2, 0)  # WM_NCLBUTTONDOWN, HTCAPTION
                    return 0
                if msg == 0x020A and self.moving:  # molette : plus grand / plus petit
                    delta = ctypes.c_short((wp >> 16) & 0xFFFF).value
                    threading.Thread(target=self.mgr.zoom, args=(self.kind, 1 if delta > 0 else -1), daemon=True).start()
                    return 0
                if msg == 0x0010:  # WM_CLOSE
                    u.DestroyWindow(hwnd)
                    return 0
                if msg == 0x0002:  # WM_DESTROY
                    u.PostQuitMessage(0)
                    return 0
            except Exception as e:
                print(f"  Carte (fenêtre) : {e!r}")
            return u.DefWindowProcW(hwnd, msg, wp, lp)

        self._proc = WNDPROC(proc)  # gardé : sinon Python le libère et Windows appelle dans le vide
        hinst = k32.GetModuleHandleW(None)
        wc = WNDCLASSW()
        wc.lpfnWndProc = self._proc
        wc.hInstance = hinst
        wc.hCursor = u.LoadCursorW(None, vp(32646))  # IDC_SIZEALL (seulement en mode déplacer : sinon la souris passe à travers)
        # 30/12 : une classe PAR fenêtre. Avec une seule classe, la 2e fenêtre (le radar) recevait sa minuterie dans le
        # code de la 1re (la carte) : il n'était jamais dessiné, donc invisible (Laurent : « tout s'affiche sauf le radar »)
        cls = f"ApexRadioOverlay_{self.kind}_{id(self)}"
        wc.lpszClassName = cls
        u.RegisterClassW(ctypes.byref(wc))
        try:
            self.dpi = (u.GetDpiForSystem() or 96) / 96.0  # Windows 10 et plus
        except Exception:
            self.dpi = 1.0
        ex = 0x00080000 | 0x00000080 | 0x08000000 | 0x00000008 | 0x00000020  # LAYERED TOOLWINDOW NOACTIVATE TOPMOST TRANSPARENT
        self.hwnd = u.CreateWindowExW(
            ex,
            cls,
            f"Apex Radio overlay {self.kind}",
            0x80000000,
            self._x,
            self._y,
            self.px(),
            self.px(),
            None,
            None,
            hinst,
            None,
        )
        if not self.hwnd:
            print(f"  Carte (fenêtre) : création impossible ({ctypes.get_last_error()})")
            self._ready.set()
            return
        try:
            frame()
        except Exception as e:
            print(f"  Carte (fenêtre) : premier dessin impossible ({e!r})")
        u.SetTimer(self.hwnd, 1, self.TIMER_MS, None)
        self._ready.set()
        msg = wintypes.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            u.TranslateMessage(ctypes.byref(msg))
            u.DispatchMessageW(ctypes.byref(msg))

    def close(self) -> None:
        if self.hwnd:
            import ctypes

            ctypes.windll.user32.PostMessageW(ctypes.c_void_p(self.hwnd), 0x0010, 0, 0)
