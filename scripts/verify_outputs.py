#!/usr/bin/env python3
"""Check local Markdown figure links and the actual speaker-note parts of a PPTX."""

import argparse
from html.parser import HTMLParser
from pathlib import Path, PureWindowsPath
import posixpath
import re
import sys
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile


ANGLE_TARGET = re.compile(r"<([^>\n]+)>")
INLINE_DESTINATION = re.compile(r"\(\s*")
LINK_DEFINITION = re.compile(r"^[ ]{0,3}\[([^\]\n]+)\]:[ \t]*", re.M)
IMAGE_REFERENCE = re.compile(r"!\[([^\]\n]*)\](?:\[([^\]\n]*)\])?")
INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")
FENCE_LINE = re.compile(r"^[ ]{0,3}(" + chr(96) + r"{3,}|~{3,})(.*)$")


class CheckError(ValueError):
    pass


class ImageTags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sources = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            source = dict(attrs).get("src")
            if source:
                self.sources.append(source)


def prose_lines(markdown):
    fence = ""
    for line in markdown.splitlines():
        mark = FENCE_LINE.match(line)
        if fence:
            if mark and mark[1].startswith(fence) and not mark[2].strip():
                fence = ""
        elif mark:
            fence = mark[1]
        else:
            yield line


def link_target(text, start):
    angle = ANGLE_TARGET.match(text, start)
    if angle:
        return angle[1]

    end = start
    depth = 0
    while end < len(text) and not text[end].isspace():
        character = text[end]
        if character == "\\" and text[end + 1:end + 2] in ("(", ")"):
            end += 2
            continue
        if character == "(":
            depth += 1
        elif character == ")":
            if depth == 0:
                break
            depth -= 1
        end += 1
    if depth:
        return ""
    return re.sub(r"\\([()])", r"\1", text[start:end])


def figure_targets(markdown):
    prose = "\n".join(INLINE_CODE.sub(" ", line) for line in prose_lines(markdown))
    definitions = {
        match[1].lower().strip(): link_target(prose, match.end())
        for match in LINK_DEFINITION.finditer(prose)
    }
    targets = []
    for match in IMAGE_REFERENCE.finditer(prose):
        alt, key = match.groups()
        inline = INLINE_DESTINATION.match(prose, match.end()) if key is None else None
        if inline:
            target = link_target(prose, inline.end())
        else:
            target = definitions.get((key or alt).lower().strip())
        if target:
            targets.append(target)
        elif key is not None:
            raise CheckError(f"Missing image reference {(key or alt).strip()}")
    tags = ImageTags()
    tags.feed(prose)
    return list(dict.fromkeys(targets + tags.sources))


def check_markdown(path):
    doc = path.resolve(strict=True)
    text = doc.read_text(encoding="utf-8-sig")
    if not text.strip():
        raise CheckError("Markdown is empty")
    local_count = 0
    warnings = []
    for target in figure_targets(text):
        windows_path = PureWindowsPath(target)
        if windows_path.is_absolute() or windows_path.drive:
            local = Path(target)
            warnings.append(f"Machine-specific figure path {target}")
        else:
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc:
                if parsed.scheme != "data":
                    warnings.append(f"Figure requires separate access {target}")
                continue
            local = doc.parent / unquote(parsed.path)
        if not local.is_file() or local.stat().st_size == 0:
            raise CheckError(f"Missing or empty figure {target}")
        try:
            local.resolve().relative_to(doc.parent)
        except ValueError:
            warnings.append(f"Figure is outside the Markdown folder {target}")
        local_count += 1
    return f"Markdown: {local_count} local figure paths verified", warnings


def name(element):
    return element.tag.rsplit("}", 1)[-1]


def child(element, *path):
    for part in path:
        if element is None:
            return None
        element = next((node for node in element if name(node) == part), None)
    return element


def namespaced_attribute(element, local_name):
    return next(
        (value for key, value in element.attrib.items() if key.endswith("}" + local_name)),
        None,
    )


def relationships(archive, part):
    folder, filename = posixpath.split(part)
    entry = posixpath.join(folder, "_rels", filename + ".rels")
    if entry not in archive.namelist():
        return {}
    return {el.get("Id"): el for el in ET.fromstring(archive.read(entry))}


def part_path(owner, relationship):
    target = relationship.get("Target", "")
    if relationship.get("TargetMode") == "External" or not target:
        raise CheckError(f"Expected an embedded package part for {owner}")
    if target.startswith("/"):
        return target[1:]
    return posixpath.normpath(posixpath.join(posixpath.dirname(owner), target))


def notes_text(archive, part):
    tree = ET.fromstring(archive.read(part))
    paragraphs = []
    for shape in tree.iter():
        if name(shape) != "sp":
            continue
        placeholder = child(shape, "nvSpPr", "nvPr", "ph")
        body = child(shape, "txBody")
        if placeholder is not None and placeholder.get("type") == "body" and body is not None:
            paragraphs.extend(el.text or "" for el in body.iter() if name(el) == "t")
    return "".join(paragraphs).strip()


def check_pptx(path, expected_slides=None):
    warnings = []
    with ZipFile(path) as archive:
        corrupt = archive.testzip()
        if corrupt:
            raise CheckError(f"Corrupt PPTX part {corrupt}")
        presentation = "ppt/presentation.xml"
        root = ET.fromstring(archive.read(presentation))
        slide_list = child(root, "sldIdLst")
        slide_ids = list(slide_list) if slide_list is not None else []
        if not slide_ids:
            raise CheckError("PPTX has no slides")
        if expected_slides is not None and len(slide_ids) != expected_slides:
            raise CheckError(f"Expected {expected_slides} slides, found {len(slide_ids)}")

        presentation_rels = relationships(archive, presentation)
        checked_notes = set()
        image_count = 0
        for number, slide_id in enumerate(slide_ids, 1):
            slide_part = part_path(presentation, presentation_rels[namespaced_attribute(slide_id, "id")])
            slide_rels = relationships(archive, slide_part)
            note_links = [
                el for el in slide_rels.values() if el.get("Type", "").endswith("/notesSlide")
            ]
            if len(note_links) != 1:
                raise CheckError(f"Slide {number} needs its own speaker notes part")
            note_part = part_path(slide_part, note_links[0])
            if note_part in checked_notes or not notes_text(archive, note_part):
                raise CheckError(f"Slide {number} has empty or shared speaker notes")
            checked_notes.add(note_part)

            slide = ET.fromstring(archive.read(slide_part))
            for element in slide.iter():
                if name(element) != "blip":
                    continue
                image_id = namespaced_attribute(element, "embed")
                linked_id = namespaced_attribute(element, "link")
                if image_id:
                    asset = part_path(slide_part, slide_rels[image_id])
                    if archive.getinfo(asset).file_size == 0:
                        raise CheckError(f"Slide {number} has an empty image part {asset}")
                    image_count += 1
                elif linked_id:
                    warnings.append(f"Slide {number} has a linked image")
        return (
            f"PPTX: {len(slide_ids)} slides, {len(checked_notes)} speaker-note bodies, "
            f"{image_count} embedded image references verified",
            warnings,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--markdown", type=Path)
    parser.add_argument("--pptx", type=Path)
    parser.add_argument("--expected-slides", type=int, help="Optional agreed slide count")
    args = parser.parse_args()
    if not (args.markdown or args.pptx):
        parser.error("provide --markdown, --pptx, or both")
    if args.expected_slides is not None and (not args.pptx or args.expected_slides < 1):
        parser.error("--expected-slides needs a PPTX and a positive count")
    try:
        results = []
        if args.markdown:
            results.append(check_markdown(args.markdown))
        if args.pptx:
            results.append(check_pptx(args.pptx, args.expected_slides))
        for summary, warnings in results:
            print(summary)
            for warning in warnings:
                print(f"Review {warning}")
    except (OSError, ValueError, BadZipFile, ET.ParseError, KeyError) as error:
        print(f"Check failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
        sys.stderr.reconfigure(errors="backslashreplace")
    sys.exit(main())
