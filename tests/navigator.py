"""Audit the isolated two-image demo without modifying the inference worker."""

import csv
import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

from PIL import Image


def stamp():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


class Navigator:
    def __init__(self, parent, graph):
        self.folder = parent / datetime.now().strftime("navigator-%Y%m%d-%H%M%S")
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=False)
        self.graph = graph
        self.runs = {}
        self.cooling = []
        self.samples = []
        print(self.folder, flush=True)

    def prepare(self, work):
        job = json.loads((work / "job.json").read_text())
        assert not job["images"] and not job["edit"]
        assert Path(job["model"]).name == self.graph["1"]["inputs"]["model"]
        assert job["prompt"] == self.graph["4"]["inputs"]["value"]
        assert (job["width"], job["height"], job["steps"], job["seed"]) == (
            1024,
            1024,
            4,
            20261217,
        )
        if job["adapters"]:
            (path, scale), = job["adapters"]
            assert Path(path).name == self.graph["3"]["inputs"]["lora"]
            assert scale == 0.4
            case = "B-RebelMJ-040"
        else:
            case = "A-Klein-Q8"
        if case in self.runs:
            raise RuntimeError("Refusing a duplicate generation")
        self.runs[case] = {"start": stamp()}
        print(case, "starting", stamp(), flush=True)
        return case

    def record(self, case, elapsed, state, host_bytes):
        thermal, pressure, swapout, footprint = state
        self.samples.append(
            dict(
                case=case,
                elapsed_s=round(elapsed, 4),
                thermal=thermal,
                pressure=pressure,
                swapout_bytes=swapout,
                worker_bytes=footprint,
                host_bytes=host_bytes,
            )
        )

    def archive(self, case, work, wall, host):
        # out.png is the exact mflux file, before ComfyUI tensor conversion.
        target = self.folder / f"{case}.png"
        shutil.copyfile(work / "out.png", target)
        text = (work / "log").read_text(errors="replace")
        matches = re.search(
            r"Applied to (\d+) layers \((\d+)/(\d+) keys matched\)", text
        )
        mlx = re.search(r"Peak MLX memory: ([0-9.]+) GB", text)
        rows = [r for r in self.samples if r["case"] == case]
        result = self.runs[case]
        result.update(
            wall_s=round(wall, 6),
            worker_peak_bytes=max(r["worker_bytes"] for r in rows),
            host_peak_bytes=max(r["host_bytes"] for r in rows),
            host_at_exit_bytes=host[3],
            peak_thermal=max(r["thermal"] for r in rows),
            pressure_levels=sorted({r["pressure"] for r in rows}),
            swapout_delta_bytes=host[2] - rows[0]["swapout_bytes"],
            cli_peak_mlx_GB=float(mlx[1]) if mlx else None,
            layers_matched_total=list(map(int, matches.groups())) if matches else None,
            bake_message="Baking LoRA" in text,
            sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        )
        print(case, result, flush=True)
        self.write_csv("samples", self.samples)
        if result["bake_message"] or (case.startswith("B") and not matches):
            raise RuntimeError("Unexpected LoRA application status")

    def write_csv(self, name, rows):
        with (self.folder / f"{name}.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)

    def finish(self, preview, total, stats, before, after):
        target = self.folder / "comparison.png"
        with Image.open(preview) as image:
            assert image.size == (2056, 1024)
            comparison = image.convert("RGB")
            comparison.save(target)
        for case, x in (("A-Klein-Q8", 0), ("B-RebelMJ-040", 1032)):
            with Image.open(self.folder / f"{case}.png") as original:
                assert original.size == (1024, 1024)
                assert (
                    original.convert("RGB").tobytes()
                    == comparison.crop((x, 0, x + 1024, 1024)).tobytes()
                )
        summary = dict(
            runs=self.runs,
            workflow_s=round(total, 6),
            cooling_inside_workflow_s=round(stats[1].cooling, 6),
            workflow_excluding_cooling_s=round(total - stats[1].cooling, 6),
            inter_run_gap_s=round(stats[1].started - stats[0].ended, 6),
            host_before_bytes=before[3],
            host_after_gc_bytes=after[3],
            swapout_delta_bytes=after[2] - before[2],
            rgb_verified=True,
            comparison_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        )
        (self.folder / "metrics.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(summary, flush=True)
