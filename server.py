# server.py
import os, time, shutil, tempfile
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

# Load the model once
from TTS.api import TTS

app = FastAPI(title="Local Voice Clone (XTTS v2)")

# One-time global model (downloads on first use ~ hundreds MB)
TTS_MODEL_NAME = "tts_models/multilingual/multi-dataset/xtts_v2"
try:
    tts = TTS(TTS_MODEL_NAME)
except Exception as e:
    # Will retry on first synth call if model download is mid-flight
    tts = None

SPEAKERS_DIR = os.path.abspath("speakers")
os.makedirs(SPEAKERS_DIR, exist_ok=True)

# Simple in-memory registry: speaker_id -> wav path
SPEAKERS = {}

@app.get("/health")
def health():
    return {"ok": True, "speakers": len(SPEAKERS)}

@app.post("/enroll")
async def enroll(name: str = Form(...), clip: UploadFile = File(...)):
    """
    Enroll your own voice: upload a short WAV/M4A/AIFF clip (10–30s).
    Returns a speaker_id you can use with /say.
    """
    # Save uploaded file to speakers folder
    ext = os.path.splitext(clip.filename or "")[1].lower() or ".wav"
    if ext not in [".wav", ".m4a", ".aiff", ".aif", ".mp3"]:
        ext = ".wav"
    sid = f"{int(time.time())}_{name.replace(' ', '_')}"
    path = os.path.join(SPEAKERS_DIR, f"{sid}{ext}")
    with open(path, "wb") as f:
        f.write(await clip.read())

    # Register
    SPEAKERS[sid] = path
    return {"speaker_id": sid, "name": name}

class SayReq(BaseModel):
    speaker_id: str
    text: str
    language: str = "en"  # xtts supports many: "en", "es", "fr", "de", ...

@app.post("/say")
def say(req: SayReq):
    """
    Generate speech (WAV) from text using the enrolled speaker.
    """
    global tts
    if req.speaker_id not in SPEAKERS:
        raise HTTPException(400, "Unknown speaker_id. Enroll first.")

    wav_path = SPEAKERS[req.speaker_id]
    # Lazy-init model if first call failed to construct earlier
    if tts is None:
        try:
            # This may trigger a download the first time
            from TTS.api import TTS as TTSClass
            tts = TTSClass(TTS_MODEL_NAME)
        except Exception as e:
            raise HTTPException(500, f"Model load error: {e}")

    # Synthesize to a temp WAV file
    with tempfile.TemporaryDirectory() as td:
        out_wav = os.path.join(td, "out.wav")
        try:
            tts.tts_to_file(
                text=req.text,
                file_path=out_wav,
                speaker_wav=wav_path,
                language=req.language
            )
        except Exception as e:
            raise HTTPException(500, f"TTS error: {e}")

        # Return bytes as audio/wav
        with open(out_wav, "rb") as f:
            data = f.read()
        return Response(content=data, media_type="audio/wav")
