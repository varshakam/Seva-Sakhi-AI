import hashlib
import os
import re
import threading
import time
from collections import OrderedDict

from google.api_core.exceptions import GoogleAPICallError
from google.auth.exceptions import DefaultCredentialsError, RefreshError, TransportError
from google.cloud import texttospeech


DEFAULT_VOICE = "kn-IN-Wavenet-A"
MAX_CHUNK_BYTES = 4500
SPEAKING_RATE = 0.82
CACHE_TTL_SECONDS = 900
CACHE_MAX_ENTRIES = 16
CACHE_MAX_BYTES = 16 * 1024 * 1024

_SENTENCE_ENDINGS = frozenset(".!?।॥。！？")
_cache: OrderedDict[
    tuple[int, str, str],
    tuple[float, tuple[bytes, ...]],
] = OrderedDict()
_cache_size = 0
_cache_lock = threading.Lock()


class KannadaTtsUnavailable(Exception):
    pass


def _byte_length(text: str) -> int:
    return len(text.encode("utf-8"))


def _sentence_segments(text: str) -> list[str]:
    segments: list[str] = []
    start = 0
    index = 0
    while index < len(text):
        char = text[index]
        if char in _SENTENCE_ENDINGS:
            end = index + 1
            while end < len(text) and text[end] in _SENTENCE_ENDINGS:
                end += 1
            while end < len(text) and text[end] in " \t\r":
                end += 1
            segments.append(text[start:end])
            start = end
            index = end
        elif char == "\n":
            end = index + 1
            while end < len(text) and text[end] == "\n":
                end += 1
            segments.append(text[start:end])
            start = end
            index = end
        else:
            index += 1
    if start < len(text):
        segments.append(text[start:])
    return segments


def split_text(text: str, max_bytes: int = MAX_CHUNK_BYTES) -> list[str]:
    if max_bytes < 1:
        raise ValueError("max_bytes must be positive")

    chunks: list[str] = []
    current = ""
    current_bytes = 0

    def flush() -> None:
        nonlocal current, current_bytes
        if current:
            chunks.append(current)
            current = ""
            current_bytes = 0

    def append(piece: str) -> None:
        nonlocal current, current_bytes
        piece_bytes = _byte_length(piece)
        if current_bytes + piece_bytes <= max_bytes:
            current += piece
            current_bytes += piece_bytes
            return
        flush()
        if piece_bytes <= max_bytes:
            current = piece
            current_bytes = piece_bytes
            return

        for token in re.findall(r"\s+|\S+", piece):
            token_bytes = _byte_length(token)
            if token_bytes <= max_bytes:
                if current_bytes + token_bytes > max_bytes:
                    flush()
                current += token
                current_bytes += token_bytes
                continue

            flush()
            fragment = ""
            fragment_bytes = 0
            for char in token:
                char_bytes = _byte_length(char)
                if fragment_bytes + char_bytes > max_bytes:
                    chunks.append(fragment)
                    fragment = ""
                    fragment_bytes = 0
                fragment += char
                fragment_bytes += char_bytes
            current = fragment
            current_bytes = fragment_bytes

    for segment in _sentence_segments(text):
        append(segment)
    flush()
    return chunks


def _cache_key(session_id: int, text: str, voice_name: str) -> tuple[int, str, str]:
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return session_id, digest, voice_name


def _get_cached(key: tuple[int, str, str]) -> tuple[bytes, ...] | None:
    global _cache_size
    now = time.monotonic()
    with _cache_lock:
        cached = _cache.get(key)
        if cached is None:
            return None
        expires_at, audio_chunks = cached
        if expires_at <= now:
            _cache_size -= sum(map(len, audio_chunks))
            del _cache[key]
            return None
        _cache.move_to_end(key)
        return audio_chunks


def _store_cached(key: tuple[int, str, str], audio_chunks: tuple[bytes, ...]) -> None:
    global _cache_size
    size = sum(map(len, audio_chunks))
    if size > CACHE_MAX_BYTES:
        return
    with _cache_lock:
        previous = _cache.pop(key, None)
        if previous is not None:
            _cache_size -= sum(map(len, previous[1]))
        _cache[key] = (time.monotonic() + CACHE_TTL_SECONDS, audio_chunks)
        _cache_size += size
        while len(_cache) > CACHE_MAX_ENTRIES or _cache_size > CACHE_MAX_BYTES:
            _, (_, evicted_chunks) = _cache.popitem(last=False)
            _cache_size -= sum(map(len, evicted_chunks))


def clear_audio_cache() -> None:
    global _cache_size
    with _cache_lock:
        _cache.clear()
        _cache_size = 0


def synthesize_kannada(
    text: str,
    session_id: int | None,
) -> tuple[tuple[bytes, ...], bool, str]:
    voice_name = os.getenv("GOOGLE_TTS_KN_VOICE", DEFAULT_VOICE).strip() or DEFAULT_VOICE
    if not voice_name.startswith("kn-IN-"):
        raise KannadaTtsUnavailable("Configured voice must be a kn-IN voice")

    key = _cache_key(session_id, text, voice_name) if session_id is not None else None
    if key is not None:
        cached = _get_cached(key)
        if cached is not None:
            return cached, True, voice_name

    try:
        client = texttospeech.TextToSpeechClient()
        voice = texttospeech.VoiceSelectionParams(
            language_code="kn-IN",
            name=voice_name,
        )
        audio_config = texttospeech.AudioConfig(
            audio_encoding=texttospeech.AudioEncoding.MP3,
            speaking_rate=SPEAKING_RATE,
        )
        audio_chunks = tuple(
            client.synthesize_speech(
                input=texttospeech.SynthesisInput(text=chunk),
                voice=voice,
                audio_config=audio_config,
                timeout=30,
            ).audio_content
            for chunk in split_text(text)
        )
    except (
        DefaultCredentialsError,
        RefreshError,
        TransportError,
        GoogleAPICallError,
        TimeoutError,
        OSError,
    ) as exc:
        raise KannadaTtsUnavailable from exc

    if not audio_chunks:
        raise KannadaTtsUnavailable("Google Cloud returned no Kannada audio")
    if key is not None:
        _store_cached(key, audio_chunks)
    return audio_chunks, False, voice_name
