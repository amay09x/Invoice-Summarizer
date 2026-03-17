"""
ocr.py
------
All Azure Computer Vision OCR logic.
Handles local file upload, URL submission, polling, and result parsing.
"""

import os
import time
from pathlib import Path
from typing import Union

import requests
from dotenv import load_dotenv

load_dotenv()

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif", ".pdf"}
MAX_FILE_SIZE_MB = 50
POLL_INTERVAL = 2.0
MAX_RETRIES = 15


class OCRError(Exception):
    """Raised when OCR processing fails."""


def _get_config() -> tuple[str, dict, dict]:
    endpoint = os.getenv("AZURE_CV_ENDPOINT", "").rstrip("/")
    key = os.getenv("AZURE_CV_KEY", "")
    if not endpoint or not key:
        raise OCRError(
            "Missing Azure credentials. Set AZURE_CV_ENDPOINT and AZURE_CV_KEY in your .env file."
        )
    read_url = f"{endpoint}/vision/v3.2/read/analyze"
    json_headers = {"Ocp-Apim-Subscription-Key": key, "Content-Type": "application/json"}
    binary_headers = {"Ocp-Apim-Subscription-Key": key, "Content-Type": "application/octet-stream"}
    return read_url, json_headers, binary_headers


def _poll(operation_url: str, api_key: str) -> dict:
    headers = {"Ocp-Apim-Subscription-Key": api_key}
    for attempt in range(1, MAX_RETRIES + 1):
        time.sleep(POLL_INTERVAL)
        resp = requests.get(operation_url, headers=headers, timeout=30)
        if resp.status_code != 200:
            raise OCRError(f"Polling failed (HTTP {resp.status_code}): {resp.text[:300]}")
        result = resp.json()
        status = result.get("status", "").lower()
        if status == "succeeded":
            return result
        if status == "failed":
            raise OCRError(f"Azure OCR job failed: {result}")
    raise OCRError(f"OCR did not complete after {MAX_RETRIES} attempts.")


def _extract_lines(raw: dict) -> list[str]:
    lines = []
    for page in raw.get("analyzeResult", {}).get("readResults", []):
        for line in page.get("lines", []):
            text = line.get("text", "").strip()
            if text:
                lines.append(text)
    return lines


def process_file(file_bytes: bytes, filename: str) -> list[str]:
    """Process a locally uploaded file (bytes)."""
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise OCRError(f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(SUPPORTED_EXTENSIONS))}")
    size_mb = len(file_bytes) / (1024 ** 2)
    if size_mb > MAX_FILE_SIZE_MB:
        raise OCRError(f"File is {size_mb:.1f} MB; maximum is {MAX_FILE_SIZE_MB} MB.")

    read_url, _, binary_headers = _get_config()
    api_key = os.getenv("AZURE_CV_KEY", "")

    resp = requests.post(read_url, headers=binary_headers, data=file_bytes, timeout=30)
    if resp.status_code != 202:
        raise OCRError(f"Upload failed (HTTP {resp.status_code}): {resp.text[:300]}")

    raw = _poll(resp.headers["Operation-Location"], api_key)
    return _extract_lines(raw)


def process_url(image_url: str) -> list[str]:
    """Process a remote image URL."""
    read_url, json_headers, _ = _get_config()
    api_key = os.getenv("AZURE_CV_KEY", "")

    resp = requests.post(read_url, headers=json_headers, json={"url": image_url}, timeout=30)
    if resp.status_code != 202:
        raise OCRError(f"Submission failed (HTTP {resp.status_code}): {resp.text[:300]}")

    raw = _poll(resp.headers["Operation-Location"], api_key)
    return _extract_lines(raw)
