#!/usr/bin/env python3
"""Cut reproducible gray/no-ghost mjlab website clips, GIFs, and posters."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

SITE = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = SITE / "assets/mjlab-simulation.json"


def run(*args):
    subprocess.run([str(a) for a in args], check=True)


def probe(path):
    return json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_streams", "-of", "json", str(path)]))["streams"][0]


def build_clip(clip):
    name = clip["name"]
    source = Path(clip["source_video"])
    info = probe(source)
    start, duration = clip["start_seconds"], clip["duration_seconds"]
    assert 0 <= start < float(info["duration"])
    assert start + duration <= float(info["duration"]) + .001
    x, y, width, height = clip["crop"]
    assert x >= 0 and y >= 0 and x+width <= info["width"] and y+height <= info["height"]
    out_w, out_h = clip["output_size"]
    common = f"crop={width}:{height}:{x}:{y},scale={out_w}:{out_h}:flags=lanczos,setsar=1"
    video = SITE / "assets/videos/mjlab-gray" / f"{name}.mp4"
    gif = SITE / "assets/gifs/mjlab-gray" / f"{name}.gif"
    poster = SITE / "assets/posters/mjlab-gray" / f"{name}.jpg"
    for p in [video, gif, poster]:p.parent.mkdir(parents=True, exist_ok=True)
    inputs = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", str(start),
              "-t", str(duration), "-i", source, "-an"]
    run(*inputs, "-map", "0:v:0", "-vf", f"{common},fps={clip['fps']}", "-c:v", "libx264",
        "-preset", "medium", "-crf", "20", "-threads", "2", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", video)
    filters = (f"{common},fps={clip['gif_fps']},split[a][b];"
               "[a]palettegen=max_colors=128:stats_mode=diff[p];"
               "[b][p]paletteuse=dither=bayer:bayer_scale=3[gif]")
    run(*inputs, "-filter_complex_threads", "1", "-filter_complex", filters,
        "-map", "[gif]", "-loop", "0", "-threads", "2", gif)
    run("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", video,
        "-frames:v", "1", "-q:v", "2", "-threads", "2", poster)
    encoded = probe(video)
    assert (encoded["width"], encoded["height"]) == (out_w, out_h)
    assert encoded["codec_name"] == "h264" and encoded["pix_fmt"] == "yuv420p"
    assert abs(float(encoded["duration"])-duration) <= 1/clip["fps"]+.001
    animated = probe(gif)
    assert animated["width"] == out_w and animated["height"] == out_h
    record = dict(clip)
    record.update({"output": str(video.relative_to(SITE)),
                   "gif": str(gif.relative_to(SITE)), "poster": str(poster.relative_to(SITE)),
                   "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                   "playback_speed": 1.0, "backend": "MuJoCo / mjlab", "show_reference": False,
                   "uniform_gray_terrain": True,
                   "video_bytes": video.stat().st_size, "gif_bytes": gif.stat().st_size})
    print(f"Prepared {name}: {start:g}–{start+duration:g}s; MP4 + GIF + poster", flush=True)
    return record


def build_assets(manifest=DEFAULT_MANIFEST):
    config = json.loads(Path(manifest).read_text())
    assert config["show_reference"] is False and config["uniform_gray_terrain"] is True
    with ThreadPoolExecutor(max_workers=2) as pool:
        records = list(pool.map(build_clip, config["clips"]))
    report = {"backend": config["backend"], "checkpoint": config["checkpoint"],
              "source_root": config["source_root"], "clips": records,
              "note": "Original-speed crops. RGB only; reference ghosts are disabled during recording."}
    if "motion_selection_note" in config:
        report["motion_selection_note"] = config["motion_selection_note"]
    (SITE/"assets/mjlab-simulation-provenance.json").write_text(json.dumps(report, indent=2)+"\n")
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    build_assets(args.manifest)


if __name__ == "__main__":main()
