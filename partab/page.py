from functools import lru_cache
from io import BytesIO

from PIL import Image

from .paths import resource_path


@lru_cache(maxsize=3)
def app_icon(size: int) -> bytes:
    with Image.open(resource_path("assets/logo.png")) as logo:
        output = BytesIO()
        logo.resize((size, size), Image.Resampling.LANCZOS).save(output, "PNG")
        return output.getvalue()


def get_html_page() -> str:
    return resource_path("templates/index.html").read_text(encoding="utf-8")


def get_waiting_page() -> str:
    return resource_path("templates/waiting.html").read_text(encoding="utf-8")
