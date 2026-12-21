"""
Voix Pocket TTS (Kyutai) pour Apex Radio, sans PyTorch : onnxruntime + numpy.

Modèle français 6 couches de Kyutai (CC BY 4.0, https://huggingface.co/kyutai/pocket-tts), converti en ONNX pour
Apex Radio (outils/pocket_export.py). Voix : Estelle (enregistrement CC0) et Paul (VCTK, CC BY 4.0), états de voix
préparés par Kyutai (kyutai/pocket-tts-without-voice-cloning).

Dossier du modèle (téléchargé une fois) :
  flow_main.onnx, flow_net.onnx, mimi_decoder.onnx  le transformeur, le réseau de flot, le décodeur audio
  text_embed.npy, tokenizer.json                     les mots -> nombres
  voix/<nom>.npz                                     l'état de chaque voix (cache K/V après l'écoute de sa voix)

Fonctionnement (comme pocket_tts) : le texte est découpé en phrases, chaque phrase est « lue » par le transformeur
après la voix, puis il produit 12,5 trames de son par seconde jusqu'à la fin de phrase ; le décodeur Mimi en fait du
son à 24 kHz.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

SAMPLE_RATE = 24000
FRAME_RATE = 12.5
LATENT = 32
TEMP = 0.3
EOS_LOGIT = -4.0
MIN_FRAMES_BEFORE_EOS = 6
MAX_TOKENS = 50
REPLACE = {
    '"': "",
    "“": "",
    "”": "",
    "„": "",
    "«": "",
    "»": "",
    "’": "'",
    "‘": "'",
    ":": ",",
    "(": "",
    ")": "",
    "[": "",
    "]": "",
    "–": ",",
}
_TERMINAL = ".!?…"
_WEAK = ",;:-–—"
_CLOSERS = "\"'”’)]»"


def prepare(text: str) -> tuple[str, int]:
    """Texte prêt pour le modèle (comme pocket_tts.prepare_text_prompt) et trames à garder après la fin."""
    text = " ".join(text.strip().translate(str.maketrans(REPLACE)).split())
    text = re.sub(r"([.!?…])\s*[,;:]", r"\1", text)
    if not text:
        raise ValueError("texte vide")
    text = text.replace(";", ",")
    after = 3 if len(text.split()) <= 4 else 1
    if not text[0].isupper():
        text = text[0].upper() + text[1:]
    core = text.rstrip(_CLOSERS + " ")
    closers = text[len(core) :].strip()
    if core and core[-1] not in _TERMINAL:
        text = (core.rstrip(_WEAK + " ") + "." + closers) if core[-1] in _WEAK else text + "."
    return text, after


def _bounds(tokens: list[int], marks: set[int]) -> list[int]:
    out, prev = [0], False
    for i, t in enumerate(tokens):
        if t in marks:
            prev = True
        else:
            if prev:
                out.append(i)
            prev = False
    out.append(len(tokens))
    return out


class PocketVoice:
    """Une voix Pocket chargée : `pcm = PocketVoice(dossier, "estelle").synth("Box box !")` -> int16 mono 24 kHz."""

    def __init__(self, folder: str | Path, voice: str, threads: int = 2, sess_options=None) -> None:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        folder = Path(folder)
        if sess_options is None:
            sess_options = ort.SessionOptions()
            sess_options.intra_op_num_threads = threads
            sess_options.inter_op_num_threads = 1
        prov = ["CPUExecutionProvider"]

        def load(name: str):
            q = folder / name.replace(".onnx", "_int8.onnx")
            return ort.InferenceSession(str(q if q.exists() else folder / name), sess_options=sess_options, providers=prov)

        self.main = load("flow_main.onnx")
        self.flow = load("flow_net.onnx")
        self.mimi = load("mimi_decoder.onnx")
        self.embed = np.load(folder / "text_embed.npy").astype(np.float32)
        self.tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.folder = folder
        self.set_voice(voice)
        self.ends = set(self.tok.encode(".!...?").ids[1:])
        self.commas = set(self.tok.encode(",;:").ids[1:])
        self.rng = np.random.default_rng()

    def set_voice(self, voice: str) -> None:
        """Change de voix (même modèle) : seul l'état de la voix est rechargé."""
        st = np.load(self.folder / "voix" / f"{voice}.npz")
        self.layers = len([k for k in st.files if k.startswith("k")])
        self.voice_kv = [st[f"{kk}{i}"].astype(np.float32) for i in range(self.layers) for kk in ("k", "v")]

    # ------------------------------------------------------------ texte
    def chunks(self, text: str) -> list[str]:
        """Découpe en morceaux de 50 jetons au plus, sur les fins de phrase (comme pocket_tts)."""
        text, _ = prepare(text)
        ids = self.tok.encode(text.strip()).ids
        segs = []
        b = _bounds(ids, self.ends)
        for i in range(len(b) - 1):
            n, s = b[i + 1] - b[i], self.tok.decode(ids[b[i] : b[i + 1]])
            if n > MAX_TOKENS:
                sub = self.tok.encode(s.strip()).ids
                sb = _bounds(sub, self.commas)
                if len(sb) > 2:
                    segs += [(sb[j + 1] - sb[j], self.tok.decode(sub[sb[j] : sb[j + 1]])) for j in range(len(sb) - 1)]
                    continue
            segs.append((n, s))
        out, cur, cn = [], "", 0
        for n, s in segs:
            if not cur:
                cur, cn = s, n
            elif cn + n > MAX_TOKENS:
                out.append(cur.strip())
                cur, cn = s, n
            else:
                cur, cn = cur + " " + s, cn + n
        if cur:
            out.append(cur.strip())
        return out

    # ------------------------------------------------------------ génération
    def _run_main(self, seq: np.ndarray, text_emb: np.ndarray, kv: list[np.ndarray]):
        feed = {"sequence": seq, "text_embeddings": text_emb}
        for i in range(self.layers):
            feed[f"k{i}"], feed[f"v{i}"] = kv[2 * i], kv[2 * i + 1]
        out = self.main.run(None, feed)
        return out[0], out[1], out[2:]

    def latents(self, chunk: str, after: int) -> np.ndarray:
        ids = np.array(self.tok.encode(chunk).ids, dtype=np.int64)
        kv = list(self.voice_kv)
        empty_seq = np.zeros((1, 0, LATENT), np.float32)
        _, _, kv = self._run_main(empty_seq, self.embed[ids][None], kv)  # le modèle « lit » la phrase
        empty_text = np.zeros((1, 0, self.embed.shape[1]), np.float32)
        seq = np.full((1, 1, LATENT), np.nan, np.float32)  # NaN = début de la parole
        max_len = int(np.ceil((len(ids) / 3.0 + 2.0) * FRAME_RATE))
        s0, t1 = np.zeros((1, 1), np.float32), np.ones((1, 1), np.float32)
        out, eos_at = [], None
        for step in range(max_len):
            hidden, eos, kv = self._run_main(seq, empty_text, kv)
            if eos[0, 0] > EOS_LOGIT and eos_at is None and step >= MIN_FRAMES_BEFORE_EOS:
                eos_at = step
            if eos_at is not None and step >= eos_at + after:
                break
            noise = self.rng.normal(0.0, TEMP**0.5, (1, LATENT)).astype(np.float32)
            x = noise + self.flow.run(None, {"c": hidden, "s": s0, "t": t1, "x": noise})[0]
            seq = x.reshape(1, 1, LATENT)
            out.append(seq)
        return np.concatenate(out, axis=1) if out else np.zeros((1, 0, LATENT), np.float32)

    def synth(self, text: str) -> np.ndarray:
        """Texte -> son int16 mono à 24 kHz."""
        parts = []
        for chunk in self.chunks(text):
            chunk, guess = prepare(chunk)
            lat = self.latents(chunk, guess + 2)
            if lat.shape[1] == 0:
                continue
            audio = self.mimi.run(None, {"latents": lat})[0].reshape(-1)
            n = min(len(audio), SAMPLE_RATE // 200)
            audio[:n] *= np.linspace(0, 1, n, dtype=np.float32)  # pas de clic au début (comme pocket_tts)
            parts.append(audio)
        if not parts:
            return np.zeros(0, np.int16)
        a = np.concatenate(parts)
        return (np.clip(a, -1, 1) * 32767).astype(np.int16)


def voice_from_safetensors(path: str | Path, out: str | Path) -> None:
    """État de voix de Kyutai (.safetensors, cache [2, 1, T, H, D] + offset par couche) -> voix/<nom>.npz (outil)."""
    import json as _j
    import struct

    raw = Path(path).read_bytes()
    n = struct.unpack("<Q", raw[:8])[0]
    head = _j.loads(raw[8 : 8 + n])
    base = 8 + n
    tens = {}
    for k, meta in head.items():
        if k == "__metadata__":
            continue
        dt = {"F32": np.float32, "I64": np.int64}[meta["dtype"]]
        a, b = meta["data_offsets"]
        tens[k] = np.frombuffer(raw[base + a : base + b], dtype=dt).reshape(meta["shape"])
    layers = sorted({int(re.search(r"layers\.(\d+)\.", k).group(1)) for k in tens})
    arrs = {}
    for i in layers:
        pre = f"transformer.layers.{i}.self_attn/"
        off = int(tens[pre + "offset"].reshape(-1)[0])
        c = tens[pre + "cache"]
        arrs[f"k{i}"] = c[0, :, :off].astype(np.float16)
        arrs[f"v{i}"] = c[1, :, :off].astype(np.float16)
    np.savez_compressed(out, **arrs)


if __name__ == "__main__":  # outil : python pocket.py <dossier> <voix> "texte" sortie.wav
    import sys
    import wave

    v = PocketVoice(sys.argv[1], sys.argv[2])
    pcm = v.synth(sys.argv[3])
    with wave.open(sys.argv[4], "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm.tobytes())
    print(json.dumps({"secondes": round(len(pcm) / SAMPLE_RATE, 2)}))
