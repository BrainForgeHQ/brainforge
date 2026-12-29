"""Attribute only unambiguous word spans to a named publisher transcript turn."""

import html
import json
import re
from collections import defaultdict
from pathlib import Path

from brainforge.importers.youtube_importer import load_asset


def words(text):
    return list(re.finditer(r"[a-z0-9]+(?:['’][a-z0-9]+)*", text, re.I))


def normalized(tokens):
    return [m[0].lower().replace("’", "'") for m in tokens]


def _clean(markup):
    return html.unescape(re.sub("<[^>]*>", "", markup)).strip()


def publisher_turns(markup, video, layout):
    if video not in markup:
        raise ValueError("Publisher page does not reference this video")
    if layout == "lex":
        for block in markup.split('<div class="ts-segment">')[1:]:
            name = re.search(r'class="ts-name">([^<]+)</span>', block)
            text = re.search(r'class="ts-text">(.*?)</span>', block, re.S)
            if name and text and name[1] in {"Jensen Huang", "Lex Fridman"}:
                yield name[1], _clean(text[1])
    elif layout == "dwarkesh":
        speaker = None
        for paragraph in re.findall(r"<p>(.*?)</p>", markup, re.S):
            if paragraph.startswith("<strong>"):
                speaker = _clean(paragraph)
            elif speaker in {"Jensen Huang", "Dwarkesh Patel"}:
                yield speaker, _clean(paragraph)
    else:
        raise ValueError("Unsupported transcript layout")


def align(paragraphs, turns, width=9):
    """Exact normalized word runs, bounded by both caption and editorial turn."""
    index = defaultdict(list)
    for turn, (speaker, text) in enumerate(turns, 1):
        tokens = normalized(words(text))
        for i in range(len(tokens) - width + 1):
            index[tuple(tokens[i:i+width])].append((speaker, turn, i))

    for number, paragraph in enumerate(paragraphs, 1):
        spans = words(paragraph)
        tokens = normalized(spans)
        runs = []
        for i in range(len(tokens) - width + 1):
            matches = index.get(tuple(tokens[i:i+width]), ())
            if len(matches) != 1:
                continue
            speaker, turn, pos = matches[0]
            key = speaker, turn, pos-i
            if runs and runs[-1][0] == key and runs[-1][2] == i+width-1:
                runs[-1][2] += 1
            else:
                runs.append([key, i, i+width])
        for (speaker, turn, offset), start, end in runs:
            if any(a < end and b > start and k != (speaker, turn, offset)
                   for k, a, b in runs):
                continue
            if ">>" in paragraph[spans[start].start():spans[end-1].end()]:
                continue
            yield {"paragraph": number, "speaker": speaker, "turn": turn,
                   "start": spans[start].start(), "end": spans[end-1].end()}


def identify(folder: Path, markup: str, layout: str, publisher: str):
    info = load_asset(folder)
    paragraphs = (folder / "transcript.md").read_text(encoding="utf-8").strip().split("\n\n")
    turns = publisher_turns(markup, info["id"], layout)
    matches = list(align(paragraphs, turns))
    if not matches:
        raise ValueError("No matching publisher turns")
    return {"publisher": publisher, "matches": matches}


def attributed(root: Path):
    """Recompute spans from current local text. Never label an entire caption window."""
    for folder in sorted((root / "assets/imports").glob("*-en-automatic")):
        if not folder.resolve().is_relative_to(root.resolve()):
            raise ValueError("Invalid asset path")
        video = folder.name[:11]
        if video not in PUBLISHERS:
            continue
        layout, publisher = PUBLISHERS[video]
        page = folder.parent / "references" / f"{layout}.html"
        if not page.is_file():
            continue
        if not page.resolve().is_relative_to(root.resolve()):
            raise ValueError("Invalid reference path")
        data = identify(folder, page.read_text(encoding="utf-8"), layout, publisher)
        paragraphs = (folder / "transcript.md").read_text(encoding="utf-8").strip().split("\n\n")
        metadata = json.loads((folder / "metadata.yaml").read_text(encoding="utf-8"))
        for match in data["matches"]:
            i = match["paragraph"] - 1
            yield {
                **match, "publisher": publisher,
                "url": f"https://youtu.be/{video}?t={metadata['starts_ms'][i] // 1000}",
                "text": paragraphs[i][match["start"]:match["end"]],
                "kind": "publisher_aligned",
            }


PUBLISHERS = {
    "vif8NQcjVf0": ("lex", "https://lexfridman.com/jensen-huang-transcript/"),
    "Hrbq66XqtCo": ("dwarkesh", "https://www.dwarkesh.com/p/jensen-huang"),
}
