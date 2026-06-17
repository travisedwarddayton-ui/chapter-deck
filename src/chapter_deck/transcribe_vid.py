"""Timestamped transcription of an existing video (faster-whisper, CPU — keeps the GPU for vLLM).
Usage: python transcribe_vid.py <video> <out_segments.json>
"""
import os, sys, json, pathlib
os.environ.setdefault("HF_HOME", "/mnt/projects/cache/huggingface")
from faster_whisper import WhisperModel

vid, out = sys.argv[1], pathlib.Path(sys.argv[2])
out.parent.mkdir(parents=True, exist_ok=True)
model = WhisperModel("small.en", device="cpu", compute_type="int8")
segments, info = model.transcribe(vid, vad_filter=True, beam_size=5)
segs = [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()} for s in segments]
out.write_text(json.dumps(segs, indent=2))
print(f"{len(segs)} segments, duration {info.duration:.0f}s -> {out}")
