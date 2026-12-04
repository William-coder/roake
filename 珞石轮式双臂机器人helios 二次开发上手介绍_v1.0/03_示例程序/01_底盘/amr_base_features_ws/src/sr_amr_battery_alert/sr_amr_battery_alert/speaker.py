"""ALSA speaker helpers (aplay), aligned with speaker_play_wav_demo.py."""

from __future__ import annotations

import os
import re
import subprocess


def _detect_aplay_device_by_keyword(listing: str, keyword: str) -> str | None:
  for line in listing.splitlines():
    if keyword not in line:
      continue
    match = re.search(r'card (\d+):', line)
    if match:
      return f'plughw:{match.group(1)},0'
  return None


def detect_hk_aplay_device() -> str | None:
  """Return plughw:N,0 for HK speaker, or CF001 if HK is not found."""
  try:
    result = subprocess.run(
      ['aplay', '-l'],
      capture_output=True,
      text=True,
      check=False,
    )
  except FileNotFoundError:
    return None

  if result.returncode != 0:
    return None

  listing = result.stdout
  return _detect_aplay_device_by_keyword(listing, 'HK') or _detect_aplay_device_by_keyword(
    listing, 'CF001'
  )


def resolve_aplay_device(device: str, auto_detect_hk: bool) -> str:
  explicit = (device or '').strip()
  if explicit:
    return explicit

  env_device = (os.environ.get('AIUI_APLAY_DEVICE') or '').strip()
  if env_device:
    return env_device

  if auto_detect_hk:
    detected = detect_hk_aplay_device()
    if detected:
      return detected

  return 'pulse'


def play_wav(wav_path: str, device: str) -> tuple[bool, str]:
  """Play a WAV file via aplay. Returns (success, message)."""
  if not os.path.isfile(wav_path):
    return False, f'WAV file not found: {wav_path}'

  cmd = ['aplay', '-q', '-D', device, wav_path]
  result = subprocess.run(cmd, capture_output=True, text=True, check=False)
  if result.returncode != 0:
    err = (result.stderr or result.stdout or '').strip()
    return False, err or f'aplay exit code {result.returncode}'

  return True, wav_path
