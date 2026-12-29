"""Acquire publisher pages locally, validate before replacing the cached pages."""

from collections import Counter
from pathlib import Path
from urllib.request import urlopen

from brainforge.speakers import PUBLISHERS, attributed, identify


def main():
    root = Path("brains/jensen")
    imports = root / "assets/imports"
    cache = imports / "references"
    cache.mkdir(exist_ok=True, parents=True)
    for video, (layout, url) in PUBLISHERS.items():
        folder = imports / f"{video}-en-automatic"
        if not folder.is_dir():
            print(f"Missing local captions for {video}")
            continue
        target = cache / f"{layout}.html"
        if not target.exists():
            with urlopen(url, timeout=30) as response:
                markup = response.read().decode("utf-8")
            identify(folder, markup, layout, url)
            target.write_text(markup, encoding="utf-8")
    counts = Counter(r["speaker"] for r in attributed(root))
    print(dict(counts))


if __name__ == "__main__":
    main()
