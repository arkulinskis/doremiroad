"""Small helpers for the parts where two people meet: the studio, own pieces, the practice diary and recitals.

    now(), text(v, n)            the time; a tidy one-line text
    code8(), secret(), digest()  a studio code people can read out, a secret for one browser, and the form it is stored in
    limited(key, n, seconds)     True when this visit already did `key` n times in the last `seconds`
    nickname(v)                  a nickname others may see, or None (no address, no link, no phone number)
    clean_events(ev, ms)         a recording made of notes, checked: [[ms, 1|0, midi, velocity]...] or None
    clean_wav(media, seconds)    a sound recording, checked and written again without any extra data: (media, seconds) or None
    today_of(text)               the player's local date, at most a day from the server's
"""
import datetime as dt
import hashlib
import io
import re
import secrets
import typing
import wave

import anvil
import anvil.server

LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"   # no I, L, O, 0 or 1: a code is often read out loud
MAX_EVENTS = 1600
WAV_RATE = 16000


def now():
    return dt.datetime.now(dt.timezone.utc)


def text(value, limit=200):
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f<>]", " ", "" if value is None else str(value))).strip()[:limit]


def code8():
    return "".join(secrets.choice(LETTERS) for _ in range(8))


def secret():
    return secrets.token_urlsafe(24)


def digest(token):
    return hashlib.sha256(str(token or "").encode("utf-8")).hexdigest()


def limited(key, n, seconds):
    store, stamp = "rate_" + key, now()
    recent = [t for t in (anvil.server.session.get(store) or [])
              if (stamp - dt.datetime.fromisoformat(t)).total_seconds() < seconds]
    if len(recent) >= n:
        return True
    typing.cast(dict, anvil.server.session)[store] = recent + [stamp.isoformat()]
    return False


def nickname(value):
    n = text(value, 24)
    if len(n) < 2 or "@" in n or "://" in n or "www." in n.lower() or len(re.findall(r"\d", n)) > 4:
        return None
    return n


def today_of(value):
    utc = now().date()
    try:
        d = dt.date.fromisoformat(str(value)[:10])
        if abs((d - utc).days) <= 1:
            return d
    except ValueError:
        pass
    return utc


def clean_events(ev, max_ms):
    """Notes only: numbers in range, in time order, at least four notes. Anything odd refuses the whole recording."""
    if not isinstance(ev, list) or not 8 <= len(ev) <= MAX_EVENTS:
        return None
    out, last, notes = [], 0, 0
    for e in ev:
        if not isinstance(e, list) or len(e) < 4:
            return None
        try:
            ms, on, midi, vel = int(e[0]), 1 if e[1] else 0, int(e[2]), int(e[3])
        except (TypeError, ValueError):
            return None
        if not last <= ms <= max_ms or not 21 <= midi <= 108 or not 0 <= vel <= 127:
            return None
        last, notes = ms, notes + on
        out.append([ms, on, midi, vel])
    return out if notes >= 4 else None


def clean_wav(media, max_seconds):
    if media is None:
        return None
    try:
        raw = media.get_bytes()
    except Exception:
        return None
    if not 2000 < len(raw) <= int(max_seconds * WAV_RATE * 2 + 5000):
        return None
    try:
        with wave.open(io.BytesIO(raw)) as w:
            if w.getnchannels() != 1 or w.getsampwidth() != 2 or w.getframerate() != WAV_RATE:
                return None
            frames = w.readframes(w.getnframes())
    except (wave.Error, EOFError):
        return None
    seconds = len(frames) / (2.0 * WAV_RATE)
    if not 1 <= seconds <= max_seconds + 0.5:
        return None
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(WAV_RATE)
        w.writeframes(frames)
    return anvil.BlobMedia("audio/wav", buf.getvalue(), name="recording.wav"), round(seconds, 1)
