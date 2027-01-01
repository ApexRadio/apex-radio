"""
Lecture de Kart Racing Pro (PiBoSo), par le plugin d'Apex Radio (plugins/krp/apexradio_krp.c, copié dans le dossier
« plugins » du jeu sous le nom apexradio_krp64.dlo). Le plugin recopie ce que le jeu lui donne dans la mémoire partagée
« Local\\ApexRadioKRP » ; KRPSource la lit et renvoie le même Snapshot que les autres jeux.

01/01/2027 : première version, demandée par un joueur (pas encore testée en jeu). Ce que le jeu ne donne pas :
températures et usure des pneus, dégâts, menu des stands (en karting, il n'y a ni arrêt ni ravitaillement).
À vérifier au premier essai : le sens gauche / droite du spotter (repère du jeu : X à droite, Z vers l'avant).
"""

from __future__ import annotations

import ctypes as C
import sys
import time

MAP_NAME = "Local\\ApexRadioKRP"
VERSION = 1
MAX_ENTRIES = 50
G = 9.81

# séances (m_iSession) quand l'épreuve est une course (m_iEventType 2) ou un défi (4)
RACE_SESSIONS = {4, 5, 6, 7}  # manche qualificative, repêchage, préfinale, finale
ST_IN_PROGRESS, ST_SEMAPHORE, ST_SIGHTING, ST_WARMUP, ST_PRESTART, ST_RACE_OVER, ST_COMPLETED, ST_ROLLING = (
    16,
    32,
    64,
    128,
    256,
    512,
    1024,
    2048,
)


class Entry(C.Structure):
    _pack_ = 4
    _fields_ = [
        ("race_num", C.c_int), ("name", C.c_char * 64), ("kart", C.c_char * 64), ("active", C.c_int),
        ("state", C.c_int), ("best_lap", C.c_int), ("num_laps", C.c_int), ("gap", C.c_int), ("gap_laps", C.c_int),
        ("penalty", C.c_int), ("pit", C.c_int), ("pos", C.c_int), ("last_lap", C.c_int), ("last_lap_num", C.c_int),
        ("track_pos", C.c_float), ("x", C.c_float), ("y", C.c_float), ("z", C.c_float), ("yaw", C.c_float),
        ("speed", C.c_float),
    ]  # fmt: skip


class Shared(C.Structure):
    _pack_ = 4
    _fields_ = [
        ("version", C.c_int), ("seq", C.c_int32), ("tick", C.c_int), ("state", C.c_int),
        ("driver", C.c_char * 100), ("kart", C.c_char * 100), ("category", C.c_char * 100),
        ("track_name", C.c_char * 100), ("track_id", C.c_char * 100), ("track_length", C.c_float),
        ("event_type", C.c_int), ("max_rpm", C.c_int), ("num_gears", C.c_int), ("max_fuel", C.c_float),
        ("engine_opt_temp", C.c_float), ("engine_alarm", C.c_float * 2), ("engine_cooling", C.c_int),
        ("session", C.c_int), ("session_state", C.c_int), ("session_length", C.c_int), ("session_laps", C.c_int),
        ("session_time", C.c_int), ("conditions", C.c_int), ("air_temp", C.c_float), ("track_temp", C.c_float),
        ("setup", C.c_char * 100),
        ("ontrack_time", C.c_float), ("track_pos", C.c_float), ("rpm", C.c_int), ("cyl_temp", C.c_float),
        ("water_temp", C.c_float), ("gear", C.c_int), ("fuel", C.c_float), ("speed", C.c_float),
        ("pos", C.c_float * 3), ("accel", C.c_float * 3), ("yaw", C.c_float), ("pitch", C.c_float), ("roll", C.c_float),
        ("steer", C.c_float), ("throttle", C.c_float), ("brake", C.c_float), ("front_brakes", C.c_float),
        ("clutch", C.c_float), ("wheel_speed", C.c_float * 4), ("wheel_material", C.c_int * 4),
        ("lap_num", C.c_int), ("last_lap", C.c_int), ("last_lap_invalid", C.c_int), ("last_lap_pos", C.c_int),
        ("best_lap", C.c_int), ("laps_recorded", C.c_int), ("split", C.c_int), ("split_time", C.c_int),
        ("split_best_diff", C.c_int), ("split_count", C.c_int),
        ("comm_count", C.c_int), ("comm_race_num", C.c_int), ("comm_type", C.c_int), ("comm_state", C.c_int),
        ("comm_reason", C.c_int), ("comm_offence", C.c_int), ("comm_pen_type", C.c_int), ("comm_pen_time", C.c_int),
        ("num_entries", C.c_int), ("overall_best", C.c_int), ("overall_best_race_num", C.c_int),
        ("entries", Entry * MAX_ENTRIES),
    ]  # fmt: skip


def _txt(b) -> str:
    try:
        return bytes(b).split(b"\0", 1)[0].decode("utf-8", "replace").strip()
    except Exception:
        return ""


def _ms(v: int) -> float | None:
    return v / 1000.0 if 0 < v < 3_600_000 else None


def session_of(event_type: int, session: int) -> tuple[str, int]:
    """(séance d'Apex, code) : essais libres, qualif, course."""
    if event_type == 4:  # défi : 0 attente, 1 essais, 2 course
        return ("course", 10) if session == 2 else ("essais", 0)
    if event_type != 2:
        return "essais", 0
    if session in RACE_SESSIONS:
        return "course", 10
    if session == 2:
        return "qualif", 5
    return "essais", 0


def phase_of(state: int) -> int:
    """Phase au sens de LMU (5 = course lancée, 8 = terminée, 4 = avant le départ)."""
    if state & (ST_RACE_OVER | ST_COMPLETED):
        return 8
    if state & ST_IN_PROGRESS:
        return 5
    return 4


DLO = "apexradio_krp64.dlo"
PROCESS = frozenset({"kart.exe"})


def bundled_dlo():
    """Le plugin fourni avec Apex (compilé par l'installateur dans plugins\\krp)."""
    from pathlib import Path

    f = Path(__file__).resolve().parent / "plugins" / "krp" / DLO
    return f if f.exists() else None


def game_dirs() -> list:
    from pathlib import Path

    from rf2 import _steam_libraries

    return [d for d in (Path(lib) / "steamapps" / "common" / "Kart Racing Pro" for lib in _steam_libraries()) if (d / "plugins").is_dir()]


def install_plugin(game_dir=None, dlo=None) -> str:
    """Copie le plugin d'Apex dans « Kart Racing Pro\\plugins » s'il n'y est pas ou s'il a changé (c'est notre propre
    fichier, sous notre nom : on ne touche à aucun autre plugin). Renvoie ce qui a été fait (pour le journal)."""
    import shutil

    dlo = dlo or bundled_dlo()
    dirs = [game_dir] if game_dir else game_dirs()
    if not dirs:
        return ""
    target = dirs[0] / "plugins" / DLO
    if not dlo:
        return "" if target.exists() else "plugin absent et pas fourni avec cette version d'Apex"
    try:
        if target.exists() and target.read_bytes() == dlo.read_bytes():
            return ""
        shutil.copy2(dlo, target)
        return "plugin Apex copié dans le dossier plugins du jeu"
    except OSError as e:
        return f"impossible de copier le plugin dans {target.parent} ({e.__class__.__name__})"


class _Page:
    def __init__(self, name: str) -> None:
        self.name = name
        self.ptr = None

    def open(self) -> bool:
        if self.ptr:
            return True
        if sys.platform != "win32":
            return False
        import ctypes.wintypes as W

        k32 = C.WinDLL("kernel32", use_last_error=True)
        k32.OpenFileMappingW.restype = W.HANDLE
        k32.OpenFileMappingW.argtypes = [W.DWORD, W.BOOL, W.LPCWSTR]
        k32.MapViewOfFile.restype = C.c_void_p
        k32.MapViewOfFile.argtypes = [W.HANDLE, W.DWORD, W.DWORD, W.DWORD, C.c_size_t]
        h = k32.OpenFileMappingW(4, False, self.name)  # FILE_MAP_READ
        if not h:
            return False
        p = k32.MapViewOfFile(h, 4, 0, 0, 0)
        if not p:
            return False
        self.ptr = p
        return True

    def read(self) -> Shared | None:
        for _ in range(5):  # lecture cohérente : seq pair et inchangé pendant la copie
            a = Shared.from_buffer_copy(C.string_at(self.ptr, C.sizeof(Shared)))
            if a.seq % 2 == 0 and C.c_int32.from_address(self.ptr + Shared.seq.offset).value == a.seq:
                return a
        return a


class KRPSource:
    """Lecture en direct de Kart Racing Pro."""

    game = "krp"

    def __init__(self, page=None) -> None:
        self.page = page or _Page(MAP_NAME)
        self._sm = None
        self._sm_t = 0.0
        self._tick = None
        self._tick_t = 0.0
        self._t0 = time.monotonic()
        self._version_said = False
        self._comm_seen = None
        self.penalties = 0
        self._installed = False

    def _get(self) -> Shared | None:
        if not self.page.open():
            return None
        now = time.monotonic()
        if self._sm is not None and now - self._sm_t < 0.015:
            return self._sm
        try:
            sm = self.page.read()
        except Exception:
            return None
        self._sm, self._sm_t = sm, now
        if sm is not None and not self._version_said and sm.version:
            self._version_said = True
            note = "" if sm.version == VERSION else f" (Apex attend la version {VERSION} : mets à jour le plugin)"
            print(f"  Kart Racing Pro : plugin Apex version {sm.version}{note}")
        return sm

    def alive(self) -> bool:
        """Le plugin écrit depuis moins de 10 s (dans les menus le jeu n'appelle plus la télémétrie : on garde l'épreuve)."""
        if not self._installed:
            self._installed = True
            try:
                msg = install_plugin()
            except Exception as e:
                msg = f"installation du plugin impossible ({e.__class__.__name__})"
            if msg:
                print(f"  Kart Racing Pro : {msg}" + (" : relance le jeu pour qu'il le charge" if "copié" in msg else ""))
        sm = self._get()
        if sm is None or sm.version <= 0:
            return False
        now = time.time()
        if sm.tick != self._tick:
            self._tick_t = now if self._tick is not None else 0.0
            self._tick = sm.tick
        if now - self._tick_t < 10:
            return True
        if sm.state < 1:
            return False
        if now - getattr(self, "_proc_t", 0) > 5:  # dans les menus : l'épreuve reste chargée tant que le jeu tourne
            from raceroom import game_running

            self._proc_t, self._proc = now, game_running(PROCESS)
        return self._proc

    def close(self) -> None:
        pass

    @staticmethod
    def _me(sm: Shared) -> int | None:
        me = _txt(sm.driver).lower()
        n = max(0, min(sm.num_entries, MAX_ENTRIES))
        for i in range(n):
            if _txt(sm.entries[i].name).lower() == me:
                return i
        return None

    # ------------------------------------------------------------ lectures rapides
    def spot_sample(self) -> dict | None:
        sm = self._get()
        if sm is None or sm.state < 2:
            return None
        pi = self._me(sm)
        n = max(0, min(sm.num_entries, MAX_ENTRIES))
        me = (float(sm.pos[0]), float(sm.pos[2]))
        ids = [i for i in range(n) if i != pi and sm.entries[i].active and not sm.entries[i].pit]
        others = [(float(sm.entries[i].x), float(sm.entries[i].z)) for i in ids]
        cars = [{"id": i, "x": o[0], "z": o[1], "yaw": float(sm.entries[i].yaw)} for i, o in zip(ids, others)]
        return {"me": me, "others": others, "t": time.monotonic() - self._t0, "cars": cars, "me_yaw": float(sm.yaw)}

    def fast_sample(self) -> dict | None:
        sm = self._get()
        if sm is None or sm.state < 2:
            return None
        return {
            "lap": int(max(0, sm.laps_recorded)),
            "f": min(1.0, max(0.0, float(sm.track_pos))),
            "pits": False,
            "speed": max(0.0, float(sm.speed)),
            "lat": float(sm.accel[0]) * G,
            "steer": max(-1.0, min(1.0, float(sm.steer) / 90.0)),
            "thr": float(sm.throttle),
            "brk": float(sm.brake),
            "alpha": [0.0] * 4,
            "ratio": [0.0] * 4,
            "temps": [[0.0, 0.0, 0.0] for _ in range(4)],
            "opt": 0.0,
            "ride": [0.0, 0.0],
            "tc": 0.0,
            "abs": 0.0,
            "bias": None,
            "farb": None,
            "rarb": None,
            "btemp": [0.0] * 4,
            "curb": 0,
        }

    # ------------------------------------------------------------ lecture complète
    def read(self):
        from telemetry import Snapshot

        s = Snapshot()
        sm = self._get()
        if sm is None or not self.alive():
            return s
        s.connected = True
        s.game = "krp"
        if sm.state < 1:
            return s
        s.on_track = sm.state >= 2
        s.track = (_txt(sm.track_name) or _txt(sm.track_id) or "Kart Racing Pro") + " (KRP)"
        s.car = _txt(sm.kart)
        s.car_model = s.car
        s.car_class = _txt(sm.category) or "Kart"
        s.driver = _txt(sm.driver)
        s.session, s.session_code = session_of(sm.event_type, sm.session)
        s.game_phase = phase_of(sm.session_state) if s.session == "course" else 5
        s.elapsed = float(sm.session_time) / 1000.0 if sm.session_time > 0 else float(sm.ontrack_time)
        if sm.session_length > 0:
            s.time_left = max(0.0, (sm.session_length - sm.session_time) / 1000.0)
            if s.session == "course":
                s.race_min_known = int(round(sm.session_length / 60000))
        elif sm.session_laps > 0:
            s.max_laps = int(sm.session_laps)

        s.track_len = float(sm.track_length) or 0.0
        s.lap_frac = min(1.0, max(0.0, float(sm.track_pos)))
        s.last_lap = _ms(sm.last_lap)
        s.best_lap = _ms(sm.best_lap)
        s.lap_invalid = False
        s.fuel_capacity = float(sm.max_fuel) if sm.max_fuel > 0 else 0.0
        s.fuel = max(0.0, float(sm.fuel))
        s.energy = None
        s.speed = max(0.0, float(sm.speed))
        s.gear = int(sm.gear)
        s.raining = 1.0 if sm.conditions == 2 else 0.0
        s.wetness = s.raining
        s.air_temp = float(sm.air_temp)
        s.track_temp = float(sm.track_temp)
        s.dents = [0] * 8
        s.in_pits = False
        s.pit_stops = 0
        try:
            s.car_state = {
                "rpm": int(sm.rpm),
                "rpm_max": int(sm.max_rpm),
                "thr": round(float(sm.throttle), 2),
                "brk": round(float(sm.brake), 2),
                "water": round(float(sm.water_temp), 1),
                "head": round(float(sm.cyl_temp), 1),
            }
        except Exception:
            s.car_state = {}

        # pénalités annoncées par la direction de course (RaceCommunication)
        pi = self._me(sm)
        if sm.comm_count != self._comm_seen:
            if self._comm_seen is not None and pi is not None and sm.comm_race_num == sm.entries[pi].race_num and sm.comm_type == 2:
                self.penalties += 1
            self._comm_seen = sm.comm_count
        s.penalties = self.penalties

        n = max(0, min(sm.num_entries, MAX_ENTRIES))
        rows = []
        for i in range(n):
            e = sm.entries[i]
            if not e.active:
                continue
            laps = int(max(0, e.num_laps)) + min(1.0, max(0.0, float(e.track_pos)))
            rows.append(
                {
                    "x": float(e.x),
                    "z": float(e.z),
                    "id": i,
                    "spd": float(e.speed),
                    "off": False,
                    "f": min(1.0, max(0.0, float(e.track_pos))),
                    "s": 0,
                    "c": 0,
                    "cls": s.car_class,
                    "p": int(e.pos),
                    "cp": int(e.pos),
                    "me": i == pi,
                    "pits": bool(e.pit),
                    "rel": "",
                    "best": _ms(e.best_lap),
                    "name": _txt(e.name),
                    "dnf": e.state in (2, 3),
                    "laps": laps,
                    "last": _ms(e.last_lap),
                    "car": _txt(e.kart),
                    "gap_ms": int(e.gap),
                    "gap_laps": int(e.gap_laps),
                }
            )
        s.cars = rows
        s.num_cars = len(rows)
        me_row = next((r for r in rows if r["me"]), None)
        if me_row is not None:
            s.laps_done = int(max(0, sm.entries[pi].num_laps))
            s.position = me_row["p"] or 1
        else:
            s.laps_done = int(max(0, sm.laps_recorded))
            s.position = 1
        s.class_position = s.position

        same = sorted((r for r in rows if r["p"] > 0), key=lambda r: r["p"])
        me_k = next((k for k, r in enumerate(same) if r["me"]), None)

        def gap(r) -> float | None:
            """Écart en secondes avec toi (positif : devant), d'après l'écart au premier donné par le jeu."""
            if me_row is None or r["gap_laps"] != me_row["gap_laps"]:
                return None
            return (me_row["gap_ms"] - r["gap_ms"]) / 1000.0

        def other(r) -> dict:
            return {
                "name": r["name"],
                "car": r["car"],
                "laps": int(r["laps"]),
                "place": r["p"],
                "last_lap": r["last"],
                "sectors": None,
                "in_pits": r["pits"],
            }

        if me_k is not None:
            for k, r in enumerate(same):
                if r["me"]:
                    continue
                o = other(r)
                o["cpos"] = k + 1
                o["gap"] = gap(r)
                o["laps_diff"] = me_row["gap_laps"] - r["gap_laps"]
                o["best"] = r["best"]
                o["id"] = r["id"]
                s.rivals.append(o)
            if me_k > 0:
                a_ = same[me_k - 1]
                s.ahead = dict(other(a_), cpos=me_k)
                a_["rel"] = "ahead"
                g = gap(a_)
                s.gap_class_ahead = g if g and g > 0 else None
                s.gap_ahead = s.gap_class_ahead
            if me_k + 1 < len(same):
                b_ = same[me_k + 1]
                s.behind = dict(other(b_), cpos=me_k + 2)
                b_["rel"] = "behind"
                g = gap(b_)
                s.gap_class_behind = -g if g and g < 0 else None
                s.gap_behind = s.gap_class_behind
        return s
