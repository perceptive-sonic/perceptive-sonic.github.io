"""Create a local female English voice-over and sentence-aligned edit timeline."""
import json
import os
from pathlib import Path
import math
import textwrap

os.environ.setdefault("HF_HOME", "/tmp/perceptive-sonic-video-models")
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
os.environ.setdefault("OMP_NUM_THREADS", "4")

import numpy as np
import soundfile as sf
import torch
from kokoro import KPipeline

BASE = Path(__file__).resolve().parent
RATE = 24000


def timestamp(value, ass=False):
    if ass:
        ticks = round(value * 100)
        return f"{ticks//360000}:{ticks//6000%60:02d}:{ticks//100%60:02d}.{ticks%100:02d}"
    ticks = round(value * 1000)
    return f"{ticks//3600000:02d}:{ticks//60000%60:02d}:{ticks//1000%60:02d},{ticks%1000:03d}"


def main():
    config = json.loads((BASE / "storyboard.json").read_text())
    audio_dir = BASE / "audio"
    out = BASE / "exports"
    audio_dir.mkdir(exist_ok=True)
    out.mkdir(exist_ok=True)
    torch.set_num_threads(4)
    pipeline = KPipeline(lang_code="a", device="cpu")
    narration = []
    captions = []
    cursor = 0.0
    index = 0
    for scene in config["scenes"]:
        scene["start"] = cursor
        local = 0.65
        scene_audio = [np.zeros(round(local * RATE), np.float32)]
        scene["cues"] = []
        for text in scene["lines"]:
            path = audio_dir / f"{scene['id']}-{index:02d}.wav"
            if path.exists():
                waveform, rate = sf.read(path, dtype="float32")
                assert rate == RATE
            else:
                chunks = [item.audio.cpu().numpy() for item in pipeline(
                    text, voice=config["voice"], speed=config["speech_speed"])]
                waveform = np.concatenate(chunks).astype(np.float32)
                # Gentle edge fades remove discontinuities between sentences.
                edge = min(round(RATE * 0.012), len(waveform)//2)
                waveform[:edge] *= np.linspace(0, 1, edge)
                waveform[-edge:] *= np.linspace(1, 0, edge)
                sf.write(path, waveform, RATE)
            duration = len(waveform)/RATE
            cue = {"text": text, "start": cursor+local, "end": cursor+local+duration,
                   "scene_time": local}
            captions.append(cue)
            scene["cues"].append(cue)
            scene_audio += [waveform, np.zeros(round(0.24*RATE), np.float32)]
            local += duration + 0.24
            index += 1
        duration = max(scene["minimum_duration"], local + 0.55)
        duration = math.ceil(duration*config["fps"])/config["fps"]
        scene["duration"] = duration
        combined = np.concatenate(scene_audio)
        combined = np.pad(combined, (0, round(duration*RATE)-len(combined)))
        sf.write(audio_dir/f"{scene['id']}.wav", combined, RATE)
        narration.append(combined)
        cursor += duration
        print(f"{scene['id']}: {duration:.2f}s, timeline {cursor:.2f}s", flush=True)
    config["duration"] = cursor
    config["voice_engine"] = "Kokoro-82M / local CPU inference / af_heart"
    sf.write(out/"narration.wav", np.concatenate(narration), RATE)
    (BASE/"timeline.json").write_text(json.dumps(config, indent=2)+"\n")
    srt = []
    ass = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 1920", "PlayResY: 1080",
           "WrapStyle: 0", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
           "Style: Default,Inter,34,&H00FFFFFF,&H00FFFFFF,&H80203320,&H80203320,0,0,0,0,100,100,0,0,3,14,0,2,100,100,48,1",
           "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for number,cue in enumerate(captions,1):
        wrapped = textwrap.wrap(cue["text"], width=88, break_long_words=False, break_on_hyphens=False)
        srt += [str(number), f"{timestamp(cue['start'])} --> {timestamp(cue['end'])}",
                "\n".join(wrapped), ""]
        ass.append(f"Dialogue: 0,{timestamp(cue['start'],True)},{timestamp(cue['end'],True)},Default,,0,0,0,,"+r"\N".join(wrapped))
    (out/"perceptive-sonic.en.srt").write_text("\n".join(srt))
    (out/"perceptive-sonic.en.ass").write_text("\n".join(ass)+"\n")
    print(f"Narration and subtitles ready: {cursor:.2f} seconds",flush=True)


if __name__ == "__main__":
    main()
