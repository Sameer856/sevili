"""Audio is decoded in memory and discarded; no raw recordings enter SQLite."""

import csv
import logging
import os
import subprocess
import threading
from pathlib import Path

LOG = logging.getLogger(__name__)
MODEL_ROOT = Path(os.getenv("MODEL_DIR", "/models"))
YAMNET_HANDLE = "https://tfhub.dev/google/yamnet/1"
LABELS = {
    "Cough": "cough",
    "Sneeze": "sneeze",
    "Crying, sobbing": "cry",
    "Screaming": "scream",
    "Groan": "groan",
    "Snoring": "snore",
    "Thump, thud": "impact",
    "Bang": "impact",
}


class AudioError(Exception):
    pass


def decode(data):
    import numpy as np

    if not data:
        raise AudioError("The audio file is empty.")
    try:
        result = subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-protocol_whitelist",
                "pipe",
                "-i",
                "pipe:0",
                "-t",
                "30",
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-f",
                "f32le",
                "pipe:1",
            ],
            input=data,
            capture_output=True,
            timeout=25,
            check=True,
        )
    except (subprocess.SubprocessError, FileNotFoundError) as exc:
        raise AudioError(
            "Unable to decode audio. Try a WAV, MP3, M4A, OGG or WebM recording (up to 30 seconds)."
        ) from exc
    waveform = np.frombuffer(result.stdout, dtype=np.float32).copy()
    if waveform.size < 8000 or not np.isfinite(waveform).all():
        raise AudioError("Please provide at least half a second of valid audio.")
    return np.clip(waveform, -1, 1)


class Models:
    def __init__(self):
        self.yamnet = None
        self.whisper = None
        self.class_names = []
        self.status = {"acoustic": "loading", "speech": "loading"}
        self.errors = {}
        self.lock = threading.Lock()

    def load(self, allow_download=False):
        MODEL_ROOT.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("TFHUB_CACHE_DIR", str(MODEL_ROOT / "tfhub"))
        os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
        if os.getenv("DISABLE_MODELS", "0") == "1":
            self.status = {"acoustic": "disabled", "speech": "disabled"}
            return
        try:
            import tensorflow_hub as hub

            self.yamnet = hub.load(YAMNET_HANDLE)
            path = self.yamnet.class_map_path().numpy().decode()
            with open(path, encoding="utf-8") as file:
                self.class_names = [row["display_name"] for row in csv.DictReader(file)]
            self.status["acoustic"] = "ready"
        except Exception:
            LOG.exception("YAMNet could not be initialized")
            self.status["acoustic"] = "unavailable"
            self.errors["acoustic"] = (
                "YAMNet is unavailable. See backend logs and retry model preparation."
            )
        try:
            from faster_whisper import WhisperModel

            self.whisper = WhisperModel(
                os.getenv("WHISPER_MODEL", "base"),
                device="cpu",
                compute_type="int8",
                cpu_threads=2,
                download_root=str(MODEL_ROOT / "whisper"),
                local_files_only=not allow_download,
            )
            self.status["speech"] = "ready"
        except Exception:
            LOG.exception("Whisper could not be initialized")
            self.status["speech"] = "unavailable"
            self.errors["speech"] = (
                "Local speech recognition is unavailable. See backend logs; typed reports still work."
            )

    def classify(self, data):
        import numpy as np

        waveform = decode(data)
        with self.lock:
            scores, _, _ = self.yamnet(waveform)
        values = scores.numpy().mean(axis=0)
        top = [
            dict(label=self.class_names[i], score=round(float(values[i]), 4))
            for i in np.argsort(values)[-5:][::-1]
        ]
        care = [
            (LABELS[name], float(values[i]))
            for i, name in enumerate(self.class_names)
            if name in LABELS
        ]
        label, score = max(care, key=lambda pair: pair[1])
        # One observation per window, not an asserted count of individual coughs.
        threshold = float(os.getenv("ACOUSTIC_THRESHOLD", "0.25"))
        return dict(
            label=label if score >= threshold else None,
            score=round(score, 4),
            top_classes=top,
            duration=round(len(waveform) / 16000, 2),
            threshold=threshold,
        )

    def transcribe(self, data, language):
        waveform = decode(data)
        with self.lock:
            segments, info = self.whisper.transcribe(
                waveform,
                language=language if language != "auto" else None,
                beam_size=3,
                vad_filter=True,
                condition_on_previous_text=False,
            )
            segments = list(segments)
        # VAD and no-speech filtering reduce, but cannot eliminate, hallucinated transcripts.
        text = " ".join(
            segment.text.strip()
            for segment in segments
            if segment.no_speech_prob < 0.65 and segment.avg_logprob > -1.2
        ).strip()
        return dict(
            text=text,
            detected_language=info.language,
            language_probability=round(info.language_probability, 3),
        )
