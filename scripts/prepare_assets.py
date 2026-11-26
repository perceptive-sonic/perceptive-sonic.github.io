#!/usr/bin/env python3
"""Build self-contained website media from local research and mjlab sources."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "website"
ASSETS = SITE / "assets"
REAL = {
    "planner-stone-up": "sonic_palnner_stone_stairs_up.mp4",
    "planner-stone-down": "sonic_planner_stone_stairs_down.mp4",
    "planner-wood-up": "sonic_planner_wooden_stairs_up.mp4",
    "planner-wood-down": "sonic_planner_wooden_stairs_down.mp4",
    "vr-indoor": "indoor_staris_travesal.mp4",
    "vr-grass": "vr_teleop_grass.mp4",
    "vr-stone-up": "vr_teleop_stone_stairs_up.mp4",
    "vr-stone-down": "vr_teleop_stone_stairs_down.mp4",
}
# Mild highlight/midtone reduction for the four bright Planner recordings.
# Apply to the original clips each time so repeated builds never accumulate edits.
VIDEO_FILTERS = {
    name: "curves=master='0/0 0.25/0.23 0.5/0.44 0.75/0.67 1/0.94'"
    for name in REAL if name.startswith("planner-")
}
SIM = {
    "walk-flat": "normal_walk_flat",
    "walk-up": "normal_walk_inverse_pyramid_stairs",
    "walk-down": "normal_walk_pyramid_stairs",
    "walk-slope": "normal_walk_rough_pyramid_slope",
    "walk-obstacles": "normal_walk_discrete_obstacles",
    "walk-rough": "normal_walk_rough",
    "jog-turn": "turn_start_jog_inverse_pyramid_stairs",
    "jog-asymmetric": "injured_torso_jog_inverse_pyramid_stairs",
    "walk-weakened": "weakened_walk_inverse_pyramid_stairs",
}


def run(*args):
    subprocess.run([str(x) for x in args], check=True, stdout=subprocess.DEVNULL)


def encode(item):
    name, source, width = item
    target = ASSETS / "videos" / f"{name}.mp4"
    filters = [f"scale={width}:-2", "setsar=1"]
    if name in VIDEO_FILTERS:
        filters.append(VIDEO_FILTERS[name])
    run("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", source,
        "-map", "0:v:0", "-an", "-vf", ",".join(filters),
        "-c:v", "libx264", "-threads", "2", "-preset", "medium", "-crf", "24",
        "-pix_fmt", "yuv420p", "-fps_mode", "passthrough", "-movflags", "+faststart", target)
    run("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", "0.1",
        "-i", target, "-frames:v", "1", "-q:v", "3",
        ASSETS / "posters" / f"{name}.jpg")
    provenance = {"output": str(target.relative_to(SITE)), "source": str(source.relative_to(ROOT))}
    if name in VIDEO_FILTERS:
        provenance["color_adjustment"] = VIDEO_FILTERS[name]
    return provenance


def export_paper_assets(paper):
    figure = paper / "figures/main_framework.pdf"
    figures = ASSETS / "figures"
    svg = figures / "method-original.svg"
    run("pdftocairo", "-svg", figure, svg)
    # Fit the standalone image to the browser viewport using the PDF viewBox.
    content = svg.read_text(encoding="utf-8")
    content = re.sub(r'(<svg\b[^>]*?)width="[^"]+" height="[^"]+"',
                     r'\g<1>width="100%" height="100%"', content, count=1)
    svg.write_bytes(content.encode("utf-8"))
    run("pdftoppm", "-scale-to", "2400", "-singlefile", "-png", figure, figures / "method")
    with Image.open(figures / "method.png") as image:
        image.save(figures / "method-static.webp", lossless=True)
    shutil.copyfile(paper / "build/main.pdf", ASSETS / "paper/perceptive-sonic.pdf")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--paper-root", type=Path,
                        default=ROOT.parent / "perceptive_sonic_paper")
    args = parser.parse_args()
    paper = args.paper_root.resolve()
    for directory in ["videos", "posters", "figures", "paper"]:
        (ASSETS / directory).mkdir(parents=True, exist_ok=True)
    tasks = [(name, ROOT / "selected_videos" / filename, 1280)
             for name, filename in REAL.items()]
    simulation_manifest = ASSETS / "mjlab-simulation.json"
    if not simulation_manifest.exists():
        tasks += [(name, ROOT / "media/readme" / f"{stem}.gif", 800)
                  for name, stem in SIM.items()]
    with ThreadPoolExecutor(max_workers=2) as pool:
        sources = list(pool.map(encode, tasks))
    if simulation_manifest.exists():
        spec = importlib.util.spec_from_file_location(
            "prepare_mjlab_gifs", SITE / "scripts/prepare_mjlab_gifs.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sources += module.build_assets(simulation_manifest)

    export_paper_assets(paper)
    shutil.copyfile(paper / "figures/paper_palette.json", ASSETS / "paper-palette.json")
    shutil.copyfile(paper / "figures/sonic_residual_terrain_success_data.json",
                    ASSETS / "terrain-results.json")
    provenance_path = ASSETS / "provenance.json"
    provenance = json.loads(provenance_path.read_text()) if provenance_path.exists() else {}
    provenance.pop("method_figure_pptx", None)
    provenance.update({
        "description": "Website media from selected real-world recordings and mjlab L6 gray_noghost student demonstrations. Original playback speed.",
        "videos": sources,
        "manuscript": "perceptive_sonic_paper/build/main.pdf (working manuscript)",
        "method_figure": "perceptive_sonic_paper/figures/main_framework.pdf (Figure 2 in the manuscript)",
        "palette": "perceptive_sonic_paper/figures/paper_palette.json",
        "results": "perceptive_sonic_paper/figures/sonic_residual_terrain_success_data.json",
        "text_sources": ["perceptive_sonic_paper/main.tex", "perceptive_sonic_paper/sections/abstract.tex",
                         "perceptive_sonic_paper/sections/method.tex", "perceptive_sonic_paper/sections/experiments.tex",
                         "perceptive_sonic_paper/tables/main_results.tex", "perceptive_sonic_paper/tables/hardware.tex"],
    })
    provenance_path.write_text(json.dumps(provenance, indent=2) + "\n")
    print(f"Prepared {len(sources)} clips, Figure 2, results, and manuscript.")


if __name__ == "__main__":
    main()
