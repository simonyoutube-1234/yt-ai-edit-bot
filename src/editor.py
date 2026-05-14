import subprocess
import random
import os
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def _run(cmd: list, check=True):
    logger.debug("FFmpeg: " + " ".join(str(c) for c in cmd))
    result = subprocess.run(cmd, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise RuntimeError(f"FFmpeg failed:\n{result.stderr}")
    return result


def get_duration(path: str) -> float:
    result = _run([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        path,
    ])
    return float(result.stdout.strip())


class Editor:
    def __init__(self, config: dict):
        self.cfg = config["editing"]
        self.temp_dir = Path(config["paths"]["temp_dir"])
        self.output_dir = Path(config["paths"]["output_dir"])
        self.music_dir = Path(config["paths"]["music_dir"])
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def create_edit(self, source_paths: list[str], output_name: str) -> str:
        """Cut clips from sources, apply effects, concatenate into one edit."""
        target_duration = self.cfg["output_duration"]
        clip_min = self.cfg["clip_min_duration"]
        clip_max = self.cfg["clip_max_duration"]

        clips = self._extract_clips(source_paths, target_duration, clip_min, clip_max)
        if not clips:
            raise RuntimeError("No clips could be extracted from source videos")

        concat_path = self.temp_dir / "concat_raw.mp4"
        self._concatenate(clips, str(concat_path))

        processed_path = self.temp_dir / "processed.mp4"
        self._apply_effects(str(concat_path), str(processed_path))

        if self.cfg["add_music"]:
            music_files = list(self.music_dir.glob("*.mp3")) + list(self.music_dir.glob("*.m4a"))
            if music_files:
                music_path = random.choice(music_files)
                with_music = self.temp_dir / "with_music.mp4"
                self._mix_music(str(processed_path), str(music_path), str(with_music))
                processed_path = with_music

        output_path = self.output_dir / f"{output_name}.mp4"
        self._trim_to_duration(str(processed_path), str(output_path), target_duration)

        # cleanup temp clips
        for c in clips:
            try:
                os.remove(c)
            except Exception:
                pass

        logger.info(f"Edit saved: {output_path}")
        return str(output_path)

    def _extract_clips(self, sources: list[str], total_target: float, clip_min: float, clip_max: float) -> list[str]:
        clips = []
        accumulated = 0.0

        random.shuffle(sources)
        for src in sources:
            if accumulated >= total_target * 1.3:
                break
            try:
                src_duration = get_duration(src)
            except Exception as e:
                logger.warning(f"Could not read duration of {src}: {e}")
                continue

            # pick 1-3 random clips from each source video
            clips_from_this = random.randint(1, 3)
            for _ in range(clips_from_this):
                clip_dur = random.uniform(clip_min, clip_max)
                max_start = src_duration - clip_dur - 1
                if max_start <= 0:
                    continue
                start = random.uniform(0, max_start)

                out = self.temp_dir / f"clip_{len(clips):04d}.mp4"
                try:
                    _run([
                        "ffmpeg", "-y",
                        "-ss", str(start),
                        "-i", src,
                        "-t", str(clip_dur),
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                        "-c:a", "aac", "-b:a", "128k",
                        "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2",
                        str(out),
                    ])
                    clips.append(str(out))
                    accumulated += clip_dur
                except Exception as e:
                    logger.warning(f"Clip extraction failed: {e}")

        return clips

    def _concatenate(self, clips: list[str], output: str):
        list_file = self.temp_dir / "concat_list.txt"
        with open(list_file, "w") as f:
            for c in clips:
                f.write(f"file '{c}'\n")

        _run([
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0",
            "-i", str(list_file),
            "-c", "copy",
            output,
        ])

    def _apply_effects(self, src: str, dst: str):
        filters = []

        if self.cfg["color_grade"]:
            # boost saturation, contrast and add a slight blue tint (edit aesthetic)
            filters.append("eq=saturation=1.4:contrast=1.15:brightness=0.02")
            filters.append("colorbalance=bs=0.05")

        if self.cfg.get("add_watermark") and self.cfg.get("watermark_text"):
            text = self.cfg["watermark_text"].replace("'", "\\'")
            filters.append(
                f"drawtext=text='{text}':fontcolor=white@0.6:fontsize=28"
                f":x=w-tw-20:y=h-th-20:font=Sans"
            )

        # fade in / fade out
        filters.append("fade=t=in:st=0:d=0.4")

        vf = ",".join(filters) if filters else "null"

        _run([
            "ffmpeg", "-y",
            "-i", src,
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
            "-c:a", "copy",
            dst,
        ])

    def _mix_music(self, video: str, music: str, output: str):
        vol_orig = 1.0 - self.cfg["music_volume"]
        vol_music = self.cfg["music_volume"]
        _run([
            "ffmpeg", "-y",
            "-i", video,
            "-stream_loop", "-1", "-i", music,
            "-filter_complex",
            f"[0:a]volume={vol_orig}[a0];[1:a]volume={vol_music}[a1];[a0][a1]amix=inputs=2:duration=first[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            output,
        ])

    def _trim_to_duration(self, src: str, dst: str, max_dur: float):
        _run([
            "ffmpeg", "-y",
            "-i", src,
            "-t", str(max_dur),
            "-c", "copy",
            dst,
        ])
