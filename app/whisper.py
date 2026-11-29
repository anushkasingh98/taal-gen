"""Local Hindi speech recognition at the application boundary."""

import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from returns.result import Failure, Result, Success


@dataclass(frozen=True, slots=True)
class WhisperConfig:
    model: Path
    cli: str = "whisper-cli"
    ffmpeg: str = "ffmpeg"


@dataclass(frozen=True, slots=True)
class RecordingError:
    status: int
    message: str


def transcribe(config: WhisperConfig, audio: bytes) -> Result[str, RecordingError]:
    if not config.model.is_file():
        return Failure(RecordingError(503, "Install the multilingual Whisper model to use the recorder."))

    try:
        with TemporaryDirectory(prefix="taalgen-") as directory:
            wav = Path(directory) / "phrase.wav"
            decoded = subprocess.run(
                [config.ffmpeg, "-nostdin", "-v", "error", "-protocol_whitelist", "pipe",
                 "-format_whitelist", "matroska,webm,mov,mp4,m4a,3gp,3g2,mj2,ogg,wav",
                 "-i", "pipe:0", "-map", "0:a:0", "-t", "91", "-ar", "16000",
                 "-ac", "1", "-c:a", "pcm_s16le", str(wav)],
                check=False, input=audio, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20,
            )
            if decoded.returncode:
                return Failure(RecordingError(422, "Could not read the recording. Record the phrase again."))
            with wave.open(str(wav), "rb") as recording:
                duration = recording.getnframes() / recording.getframerate()
                if duration > 90:
                    return Failure(RecordingError(413, "Record a phrase of 90 seconds or less."))
            output = Path(directory) / "transcript"
            subprocess.run(
                [config.cli, "-ng", "-m", str(config.model), "-l", "hi", "-f", str(wav),
                 "-bs", "3", "-bo", "1", "-nf",
                 "--prompt", "कथक के बोल। धा धिन ना तिन ता तू गे के कि का कत धि ति तक तत थेई धागे तिरकिट।",
                 "-otxt", "-of", str(output)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=max(180, 60 + 5 * duration),
            )
            phrase = output.with_suffix(".txt").read_text(encoding="utf-8").strip()
            if not phrase:
                return Failure(RecordingError(422, "No speech was recognized. Try speaking again."))
            return Success(phrase)
    except subprocess.TimeoutExpired as error:
        if error.cmd[0] == config.ffmpeg:
            return Failure(RecordingError(504, "Audio conversion timed out. Retry the recording."))
        return Failure(RecordingError(504, "Local Whisper timed out. Retry this recording or record a shorter phrase."))
    except FileNotFoundError:
        return Failure(RecordingError(503, "Check the local ffmpeg, Whisper CLI and model installation."))
    except (OSError, subprocess.CalledProcessError, UnicodeError, wave.Error, EOFError):
        return Failure(RecordingError(503, "Local transcription failed. Check the recorder setup or use Wispr."))
