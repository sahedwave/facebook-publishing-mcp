"""Scheduled AI content generation and autonomous publishing.

Requires an explicitly configured OpenAI or Anthropic API key. The scheduler
is disabled unless AUTOPILOT_ENABLED=true and AUTO_PUBLISH_ENABLED=true.
"""
from __future__ import annotations

import asyncio
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from .browser import browser_agent


class AutopilotError(RuntimeError):
    pass


class Autopilot:
    def __init__(self, database_path: str):
        self.database_path = database_path
        self.enabled = os.getenv("AUTOPILOT_ENABLED", "false").lower() == "true"
        self.provider = os.getenv("AI_PROVIDER", "").lower()
        self.api_key = os.getenv("AI_API_KEY", "")
        self.model = os.getenv("AI_MODEL", "")
        self.timezone = ZoneInfo(os.getenv("TIMEZONE", "Asia/Dhaka"))
        self.times = [x.strip() for x in os.getenv("POST_TIMES", "10:00,19:00").split(",") if x.strip()]
        self.daily_limit = max(1, min(8, int(os.getenv("DAILY_POST_LIMIT", "2"))))
        self.categories = [x.strip() for x in os.getenv(
            "CONTENT_CATEGORIES", "Islamic reflections,science,history,interesting facts,entertainment"
        ).split(",") if x.strip()]
        self._lock = asyncio.Lock()
        Path(database_path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS autopilot_runs (
                slot_id TEXT PRIMARY KEY,
                local_date TEXT NOT NULL,
                category TEXT NOT NULL,
                content TEXT,
                status TEXT NOT NULL,
                result TEXT,
                error TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.database_path, timeout=30)
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def status(self) -> dict:
        now = datetime.now(self.timezone)
        with self._connect() as db:
            rows = db.execute(
                "SELECT slot_id, category, status, error, created_at FROM autopilot_runs ORDER BY created_at DESC LIMIT 10"
            ).fetchall()
        return {
            "enabled": self.enabled,
            "auto_publish_enabled": browser_agent.auto_publish,
            "provider_configured": self.provider in {"openai", "anthropic"} and bool(self.api_key and self.model),
            "provider": self.provider or None,
            "model": self.model or None,
            "timezone": str(self.timezone),
            "post_times": self.times,
            "daily_limit": self.daily_limit,
            "categories": self.categories,
            "local_time": now.isoformat(),
            "recent_runs": [
                {"slot_id": r[0], "category": r[1], "status": r[2], "error": r[3], "created_at": r[4]}
                for r in rows
            ],
        }

    async def generate(self, category: str, recent_topics: list[str]) -> str:
        if not self.api_key or not self.model or self.provider not in {"openai", "anthropic"}:
            raise AutopilotError("Configure AI_PROVIDER, AI_API_KEY, and AI_MODEL.")
        prompt = (
            "You are the editorial AI for Nexora, a Bangladesh-focused general-interest Facebook Page. "
            f"Create one original, engaging Facebook post in category: {category}. "
            "Use natural, readable English unless the category clearly benefits from Bangla; do not mix languages awkwardly. "
            "Keep it around 80-180 words, with a strong opening and 2-4 relevant hashtags. "
            "Do not invent statistics, quotations, religious citations, Quran verses, hadith references, or historical facts. "
            "For Islamic topics, avoid attributing words to scripture or scholars unless certain; prefer a clearly labelled reflection. "
            "For science, distinguish established facts from hypotheses. Avoid medical, financial, political persuasion, hate, "
            "harassment, misinformation, copyrighted lyrics, and sensational claims. Output only the post text. "
            f"Do not repeat these recent post openings: {json.dumps(recent_topics[-10:])}"
        )
        async with httpx.AsyncClient(timeout=60) as client:
            if self.provider == "openai":
                response = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={"model": self.model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.7},
                )
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
            else:
                response = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
                    json={"model": self.model, "max_tokens": 700, "messages": [{"role": "user", "content": prompt}]},
                )
                response.raise_for_status()
                content = "\n".join(x.get("text", "") for x in response.json().get("content", []) if x.get("type") == "text")
        content = content.strip()
        if not content or len(content) > 6000:
            raise AutopilotError("The AI provider returned empty or oversized content.")
        return content

    async def run_slot(self, slot_id: str, category: str, local_date: str) -> dict:
        if not self.enabled:
            raise AutopilotError("AUTOPILOT_ENABLED is false.")
        if not browser_agent.auto_publish:
            raise AutopilotError("AUTO_PUBLISH_ENABLED is false; no autonomous publishing is permitted.")
        async with self._lock:
            with self._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                count = db.execute(
                    "SELECT COUNT(*) FROM autopilot_runs WHERE local_date=? AND status IN ('submitted','publishing')",
                    (local_date,),
                ).fetchone()[0]
                if count >= self.daily_limit:
                    db.rollback()
                    return {"status": "daily_limit_reached", "daily_limit": self.daily_limit}
                cur = db.execute(
                    "INSERT OR IGNORE INTO autopilot_runs(slot_id, local_date, category, status) VALUES (?, ?, ?, 'generating')",
                    (slot_id, local_date, category),
                )
                if cur.rowcount == 0:
                    db.rollback()
                    return {"status": "already_processed", "slot_id": slot_id}
                db.commit()
            try:
                with self._connect() as db:
                    topics = [r[0] for r in db.execute(
                        "SELECT substr(content,1,90) FROM autopilot_runs WHERE content IS NOT NULL ORDER BY created_at DESC LIMIT 10"
                    ).fetchall()]
                content = await self.generate(category, topics)
                with self._connect() as db:
                    db.execute(
                        "UPDATE autopilot_runs SET content=?, status='publishing', updated_at=CURRENT_TIMESTAMP WHERE slot_id=?",
                        (content, slot_id),
                    )
                result = await browser_agent.publish_post(content)
                with self._connect() as db:
                    db.execute(
                        "UPDATE autopilot_runs SET status='submitted', result=?, updated_at=CURRENT_TIMESTAMP WHERE slot_id=?",
                        (json.dumps(result), slot_id),
                    )
                return {"status": "submitted", "slot_id": slot_id, "category": category, "content": content, "result": result}
            except Exception as exc:
                with self._connect() as db:
                    db.execute(
                        "UPDATE autopilot_runs SET status='failed', error=?, updated_at=CURRENT_TIMESTAMP WHERE slot_id=?",
                        (str(exc)[:1000], slot_id),
                    )
                raise

    async def tick(self) -> None:
        if not self.enabled or not browser_agent.auto_publish:
            return
        now = datetime.now(self.timezone).replace(second=0, microsecond=0)
        hm = now.strftime("%H:%M")
        if hm not in self.times:
            return
        slot_index = self.times.index(hm)
        category = self.categories[(now.timetuple().tm_yday + slot_index) % len(self.categories)]
        await self.run_slot(f"{now.date().isoformat()}-{hm}", category, now.date().isoformat())

    async def run_now(self) -> dict:
        now = datetime.now(self.timezone)
        slot_id = f"manual-{now.strftime('%Y%m%d-%H%M%S')}"
        category = self.categories[now.timetuple().tm_yday % len(self.categories)]
        return await self.run_slot(slot_id, category, now.date().isoformat())

    async def serve(self) -> None:
        while True:
            try:
                await self.tick()
            except Exception:
                # Errors are persisted per slot; keep the scheduler alive.
                pass
            await asyncio.sleep(20)


