"""Larkspur, the book's made-up desktop program: pictures with locked notes attached."""
import io
from pathlib import Path

from cryptography.fernet import Fernet
from PIL import Image

from larkspur import VERSION
from larkspur._vendor import appdirs


def settings_folder() -> Path:
    return Path(appdirs.user_data_dir("Larkspur", appauthor=False))


def thumbnail(image_bytes: bytes, edge: int = 64) -> bytes:
    picture = Image.open(io.BytesIO(image_bytes))
    picture.thumbnail((edge, edge))
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def lock(note: str, key: bytes) -> bytes:
    return Fernet(key).encrypt(note.encode())


def unlock(locked: bytes, key: bytes) -> str:
    return Fernet(key).decrypt(locked).decode()


def newest(url: str) -> str:
    import requests
    return requests.get(url, timeout=10).json()["version"]


if __name__ == "__main__":
    print("larkspur", VERSION, "settings in", settings_folder())
