#!/usr/bin/env python3
"""
YouTube AI Edit Bot
Ollama picks a celebrity → yt-dlp downloads clips → FFmpeg edits → YouTube API uploads
"""

import yaml
import logging
import schedule
import time
import sys
import re
import os
from datetime import datetime
from pathlib import Path

from src.ai_manager import AIManager
from src.downloader import Downloader
from src.editor import Editor
from src.uploader import Uploader


def setup_logging(log_dir: str):
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    log_file = Path(log_dir) / f"bot_{datetime.now():%Y%m%d}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler(sys.stdout),
        ],
    )


def load_config(path="config.yaml") -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def safe_filename(text: str) -> str:
    return re.sub(r"[^\w\-]", "_", text)[:60]


def run_pipeline(config: dict):
    logger = logging.getLogger("pipeline")
    ai = AIManager(config)
    downloader = Downloader(config)
    editor = Editor(config)
    uploader = Uploader(config)

    try:
        # Step 1: AI picks celebrity and search query
        logger.info("Step 1/4 — AI picking celebrity...")
        idea = ai.pick_celebrity_and_search_query()
        person = idea["person"]
        query = idea["search_query"]
        language = idea.get("language", "english")
        logger.info(f"Person: {person} | Query: '{query}' | Reason: {idea.get('reason')}")

        # Step 2: Download clips
        logger.info("Step 2/4 — Downloading source clips from YouTube...")
        source_videos = downloader.search_and_download(query)
        if not source_videos:
            logger.warning("No videos downloaded — skipping this run")
            return

        # Step 3: Edit
        logger.info("Step 3/4 — Editing clips into a video...")
        output_name = f"{safe_filename(person)}_{datetime.now():%Y%m%d_%H%M%S}"
        edit_path = editor.create_edit(source_videos, output_name)

        # Step 4: Generate metadata and upload
        logger.info("Step 4/4 — Generating metadata and uploading to YouTube...")
        meta = ai.generate_video_metadata(person, language)
        url = uploader.upload(
            video_path=edit_path,
            title=meta["title"],
            description=meta["description"],
            tags=meta["tags"],
        )

        logger.info(f"=== Done! Video live at: {url} ===")

    except Exception as e:
        logger.exception(f"Pipeline failed: {e}")


def main():
    config = load_config()
    setup_logging(config["paths"]["logs_dir"])
    logger = logging.getLogger("main")

    # Authenticate YouTube API once at startup (opens browser link)
    uploader = Uploader(config)
    uploader.authenticate()

    if "--once" in sys.argv:
        logger.info("Running once (--once flag)")
        run_pipeline(config)
        return

    upload_time = config.get("schedule_time", "21:00")
    logger.info(f"Bot started — uploading daily at {upload_time} (server local time)")

    schedule.every().day.at(upload_time).do(run_pipeline, config)

    logger.info(f"Waiting for next scheduled run at {upload_time}...")
    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    main()
