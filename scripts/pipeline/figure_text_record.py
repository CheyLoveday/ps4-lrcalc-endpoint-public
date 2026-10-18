"""Capture actual publication-visible text while a figure is rendered."""
from pathlib import Path
import hashlib
import json


def record_figure_text(fig, image: Path) -> None:
    from matplotlib.text import Text
    fig.canvas.draw()
    texts = [{"text": item.get_text()} for item in fig.findobj(match=Text) if item.get_visible() and item.get_text()]
    payload = {"schema_id": "ps4lr_figure_text_v1", "image_sha256": hashlib.sha256(image.read_bytes()).hexdigest(), "coverage": "all visible Matplotlib Text artists after draw", "texts": texts}
    image.with_suffix(".text.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
