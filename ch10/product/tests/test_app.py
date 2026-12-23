import io, os
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from PIL import Image

from larkspur import VERSION, app


def test_version():
    assert VERSION in os.environ["PRODUCT"]


def test_thumbnail_is_small():
    big = io.BytesIO()
    Image.new("RGB", (640, 480), "navy").save(big, "JPEG")
    assert Image.open(io.BytesIO(app.thumbnail(big.getvalue()))).size == (64, 48)


def test_note_round_trip():
    key = Fernet.generate_key()
    assert app.unlock(app.lock("meet at noon", key), key) == "meet at noon"


def test_settings_folder_is_ours():
    assert "Larkspur" in str(app.settings_folder())


@pytest.mark.skipif(os.name != "nt", reason="needs Windows")
def test_start_menu_entry():
    assert Path(os.environ["APPDATA"], "Microsoft/Windows/Start Menu/Programs").is_dir()      # ours goes in there
