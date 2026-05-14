import os
import logging
from pathlib import Path
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
import json

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


class Uploader:
    def __init__(self, config: dict):
        self.cfg = config["youtube"]
        self.credentials_path = config["paths"]["credentials"]
        self.token_path = config["paths"]["token"]
        self.default_tags = self.cfg.get("default_tags", [])
        self.youtube = None

    def authenticate(self):
        creds = None
        if Path(self.token_path).exists():
            creds = Credentials.from_authorized_user_file(self.token_path, SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not Path(self.credentials_path).exists():
                    raise FileNotFoundError(
                        f"Missing {self.credentials_path}\n"
                        "Download OAuth 2.0 credentials from Google Cloud Console "
                        "and save as client_secrets.json"
                    )
                flow = InstalledAppFlow.from_client_secrets_file(
                    self.credentials_path, SCOPES
                )
                # For headless server: use local server on port 8080
                creds = flow.run_local_server(port=8080, open_browser=False)

            with open(self.token_path, "w") as f:
                f.write(creds.to_json())

        self.youtube = build("youtube", "v3", credentials=creds)
        logger.info("YouTube API authenticated")

    def upload(self, video_path: str, title: str, description: str, tags: list[str]) -> str:
        """Upload video and return the YouTube video URL."""
        if not self.youtube:
            self.authenticate()

        all_tags = list(set(tags + self.default_tags))

        body = {
            "snippet": {
                "title": title[:100],
                "description": description,
                "tags": all_tags[:500],
                "categoryId": self.cfg["category_id"],
            },
            "status": {
                "privacyStatus": self.cfg["privacy_status"],
                "selfDeclaredMadeForKids": False,
            },
        }

        media = MediaFileUpload(
            video_path,
            mimetype="video/mp4",
            resumable=True,
            chunksize=10 * 1024 * 1024,  # 10 MB chunks
        )

        logger.info(f"Uploading: {title}")
        request = self.youtube.videos().insert(
            part=",".join(body.keys()),
            body=body,
            media_body=media,
        )

        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                pct = int(status.progress() * 100)
                logger.info(f"Upload progress: {pct}%")

        video_id = response["id"]
        url = f"https://www.youtube.com/watch?v={video_id}"
        logger.info(f"Uploaded successfully: {url}")
        return url
