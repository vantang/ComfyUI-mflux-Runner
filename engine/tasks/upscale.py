"""SeedVR2 takes a target short edge or a scale, never prompt/denoising arguments."""

from dataclasses import dataclass
from typing import ClassVar

from .options import check_adapters, check_seed, model_args, number


@dataclass(frozen=True)
class Upscale:
    name: ClassVar[str] = "mflux-upscale-seedvr2"
    task: ClassVar[str] = "upscale"

    @staticmethod
    def load_cli():
        from mflux.models.seedvr2.cli import seedvr2_upscale

        return seedvr2_upscale

    def validate(self, job, image_count, default_steps):
        if image_count != 1:
            raise ValueError("SeedVR2 requires one source image.")
        check_adapters(job, False)
        check_seed(job)
        number(job["softness"], "Softness", 0, 1)
        short, long = sorted(job["source_size"])
        number(short, "Short edge", 1, 8192, integer=True)
        number(long, "Long edge", 1, 8192, integer=True)
        resolution = job["resolution"]
        if resolution in ("2x", "3x"):
            target = int(resolution[0]) * short // 16 * 16
            if target < 64:
                raise ValueError("The aligned target short edge must be at least 64 pixels.")
        else:
            target = number(resolution, "Target short edge", 64, 4096, integer=True)
        # Bound the long side too, including panoramic source images and native padding.
        padded_short = (target + 15) // 16 * 16
        padded_long = ((long * target + short - 1) // short + 15) // 16 * 16
        if padded_long > 4096 or padded_long * padded_short > 8_388_608:
            raise ValueError("SeedVR2 output exceeds 4096 per side or 8 Mi pixels. Use a smaller short edge.")
        return 1

    def arguments(self, job):
        return [
            *model_args(self.name, job, base=False),
            "--seed", str(job["seed"]),
            "--image-path", job["images"][0],
            "--resolution", str(job["resolution"]),
            "--softness", str(job["softness"]),
        ]
