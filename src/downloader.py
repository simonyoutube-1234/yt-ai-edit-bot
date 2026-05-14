import yt_dlp
import os
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class Downloader:
    def __init__(self, config: dict):
        self.cfg = config["search"]
        self.temp_dir = Path(config["paths"]["temp_dir"])
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def search_and_download(self, query: str, max_videos: int = None) -> list[str]:
        """Search YouTube and download up to max_videos clips. Returns list of file paths."""
        max_videos = max_videos or self.cfg["max_source_videos"]

        ydl_opts = {
            "format": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best",
            "outtmpl": str(self.temp_dir / "source_%(id)s.%(ext)s"),
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "match_filter": self._duration_filter,
            "merge_output_format": "mp4",
        }

        search_url = (
            f"ytsearch{max_videos * 3}:{query}"  # over-fetch, filter by duration
        )

        downloaded = []
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            try:
                logger.info(f"Searching YouTube: '{query}'")
                info = ydl.extract_info(search_url, download=False)
                entries = info.get("entries", [])

                for entry in entries:
                    if len(downloaded) >= max_videos:
                        break
                    if entry is None:
                        continue
                    duration = entry.get("duration", 0)
                    if duration < self.cfg["min_duration"] or duration > self.cfg["max_duration"]:
                        continue

                    video_id = entry["id"]
                    out_path = self.temp_dir / f"source_{video_id}.mp4"
                    if out_path.exists():
                        downloaded.append(str(out_path))
                        continue

                    logger.info(f"Downloading: {entry.get('title', video_id)}")
                    ydl.download([entry["webpage_url"]])

                    if out_path.exists():
                        downloaded.append(str(out_path))

            except Exception as e:
                logger.error(f"Download error: {e}")

        logger.info(f"Downloaded {len(downloaded)} source videos")
        return downloaded

    def _duration_filter(self, info_dict):
        duration = info_dict.get("duration", 0)
        if duration < self.cfg["min_duration"]:
            return "Video too short"
        if duration > self.cfg["max_duration"]:
            return "Video too long"
        return None
