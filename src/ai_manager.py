import ollama
import json
import logging
import re

logger = logging.getLogger(__name__)


class AIManager:
    def __init__(self, config: dict):
        self.model = config["ollama"]["model"]
        self.client = ollama.Client(host=config["ollama"]["host"])

    def _chat(self, prompt: str) -> str:
        response = self.client.chat(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            options={"temperature": 0.8},
        )
        return response["message"]["content"].strip()

    def pick_celebrity_and_search_query(self) -> dict:
        """Ask Ollama to pick a trending celebrity and build a search query."""
        prompt = """You are a YouTube content strategist. Pick ONE currently popular celebrity, athlete, or public figure and generate a YouTube search query to find their best viral clips.

Return ONLY valid JSON, no explanation:
{
  "person": "Full Name",
  "language": "english or german",
  "search_query": "search query for YouTube",
  "reason": "why this person is trending now"
}

Choose from sports stars, musicians, actors, or internet personalities. Alternate between English and German content."""

        raw = self._chat(prompt)
        # extract JSON even if model adds text around it
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            raise ValueError(f"Ollama did not return valid JSON: {raw}")
        return json.loads(match.group())

    def generate_video_metadata(self, person: str, language: str) -> dict:
        """Generate title, description and tags for the finished edit."""
        if language == "german":
            lang_instruction = "Write the title and description in German."
        else:
            lang_instruction = "Write the title and description in English."

        prompt = f"""You are a YouTube editor. Create metadata for a fan edit video about {person}.
{lang_instruction}

Return ONLY valid JSON:
{{
  "title": "catchy video title (max 70 chars, include #{person.split()[0]})",
  "description": "2-3 sentence description with relevant hashtags",
  "tags": ["tag1", "tag2", "tag3", "tag4", "tag5", "tag6", "tag7", "tag8"]
}}"""

        raw = self._chat(prompt)
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            raise ValueError(f"Ollama did not return valid JSON: {raw}")
        return json.loads(match.group())
