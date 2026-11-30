# -*- coding: utf-8 -*-
"""Сохранение базы между деплоями: снапшоты game.db в GitHub-репозиторий.

Нужны переменные окружения:
  GITHUB_TOKEN  — токен с правом Contents: read/write на репозиторий
  GITHUB_REPO   — owner/repo, куда кладём базу
  GITHUB_BRANCH — ветка, по умолчанию main
  GITHUB_DB_PATH— путь файла в репозитории, по умолчанию game.db

Без токена модуль молчит: бот работает, но база живёт только в контейнере.
"""
import asyncio
import base64
import json
import logging
import os
import urllib.error
import urllib.request

TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
REPO = os.getenv("GITHUB_REPO", "").strip()
BRANCH = os.getenv("GITHUB_BRANCH", "main").strip() or "main"
REMOTE_PATH = os.getenv("GITHUB_DB_PATH", "game.db").strip() or "game.db"

API = "https://api.github.com"


def _headers():
    return {
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "econ-bot-persist",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def _get_remote():
    url = f"{API}/repos/{REPO}/contents/{REMOTE_PATH}?ref={BRANCH}"
    req = urllib.request.Request(url, headers=_headers())
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def restore(local_path: str) -> bool:
    """Скачать базу из репозитория перед стартом."""
    if not (TOKEN and REPO):
        return False
    try:
        meta = _get_remote()
        if not meta:
            logging.info("persist: remote db not found, starting fresh")
            return False
        raw = base64.b64decode(meta["content"])
        with open(local_path, "wb") as f:
            f.write(raw)
        logging.info("persist: restored %s bytes from %s", len(raw), REMOTE_PATH)
        return True
    except Exception as e:
        logging.warning("persist: restore failed: %s", e)
        return False


def upload(local_path: str) -> bool:
    """Залить текущую базу в репозиторий."""
    if not (TOKEN and REPO):
        return False
    try:
        with open(local_path, "rb") as f:
            data = f.read()
    except OSError:
        return False
    payload = {
        "message": "db snapshot",
        "content": base64.b64encode(data).decode(),
        "branch": BRANCH,
    }
    try:
        meta = _get_remote()
        if meta:
            payload["sha"] = meta["sha"]
        req = urllib.request.Request(
            f"{API}/repos/{REPO}/contents/{REMOTE_PATH}",
            data=json.dumps(payload).encode(),
            headers=_headers(),
            method="PUT",
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            r.read()
        logging.info("persist: uploaded %s bytes", len(data))
        return True
    except Exception as e:
        logging.warning("persist: upload failed: %s", e)
        return False


async def backup_loop(local_path: str, interval: int = 300):
    if not (TOKEN and REPO):
        logging.info("persist: disabled (no GITHUB_TOKEN/GITHUB_REPO)")
        return
    loop = asyncio.get_running_loop()
    while True:
        await asyncio.sleep(interval)
        try:
            await loop.run_in_executor(None, upload, local_path)
        except Exception as e:
            logging.warning("persist: backup loop error: %s", e)
