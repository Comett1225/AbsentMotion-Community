import argparse
import functools
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
BUNDLE_LIMIT = 20 * 1024 * 1024
PRESET_LIMIT = 1 * 1024 * 1024
EFFECT_LIMIT = 512 * 1024
BRUSH_LIMIT = 1 * 1024 * 1024
BRUSH_IMAGE_LIMIT = 512 * 1024
THEME_LIMIT = 64 * 1024
THEME_NAME_LIMIT = 40
THEME_COLOURS = frozenset({"TopBar","PreviewBg","TimelineBg","Panel","PanelInset","Button","Field","FieldHi","Chosen","Well","Deepest","Line","MenuLine","KeyDigit","KeySymbol","Scrim","PressEditor","OnDark","OnDarkDim","Caption","Faint","Inactive","OnScrim","Accent","AccentLit","AccentGlow","AccentDeep","OnAccent","Cool","CoolDeep","Gold","Favorite","Warning","Bookmark","LayerBar","LayerBarStripe","TextBar","TextBarStripe","AudioBar","AudioWave","OnBar","OnAudioBar","HomeBg","Card","SheetBg","Navy","HomeAccent","OnNavy","OnNavyAccent","NavyHi","NavyLine","HomeInk","HomeMid","HomeDim","HomeFaint","HomeLine","HomePanel","HomeDrawer","SwitchOff","Thumb","MenuScrim","PressHome","SelectionBorder","SelectionHandle"})
THEME_DEVICES = ("phone", "tablet", "computer")
THEME_COLOUR_PATTERN = re.compile(r"#(?:[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})")
BRUSH_IMAGE_SIDE = 1024
BRUSH_NUMBERS = {
    "hardness": (0.0, 1.0),
    "minSize": (0.0, 1.0),
    "curve": (0.1, 5.0),
    "spacing": (0.0, 2.0),
    "flow": (0.01, 1.0),
    "fade": (0.0, 1.0),
    "grain": (0.0, 1.0),
    "grainSize": (0.05, 1000.0),
}
EFFECT_SKSL_LIMIT = 64 * 1024
EFFECT_PARAM_LIMIT = 32
EFFECT_PACK_LIMIT = 200
OLD_EFFECT_PACK_LIMIT = 20
BIG_PACK_VERSION = 79
OFFICIAL_EFFECT_LIMIT = 8 * 1024 * 1024
OFFICIAL_PACK_LIMIT = 500
EFFECT_THUMB_SIDE = 192
EFFECT_HERO_SIDE = 720
EFFECT_THUMB_LIMIT = 150 * 1024
EFFECT_HERO_LIMIT = 150 * 1024
EFFECT_THUMB_FRAMES = 90
EFFECT_THUMB_MS = 3000
EFFECT_CATEGORIES = frozenset({"color", "drawing", "blur", "distort", "procedural", "3d", "move", "repeat", "key", "opacity", "text", "other"})
EFFECT_PARAM_TYPES = frozenset({"float", "angle", "point", "wheel", "color", "switch", "choice", "text"})
MANIFEST_LIMIT = 1 * 1024 * 1024
THUMB_LIMIT = 4 * 1024 * 1024
ENTRY_COUNT_LIMIT = 2000
UNPACKED_LIMIT = 2 * 1024 * 1024 * 1024
ZIP_ERRORS = (zipfile.BadZipFile, zipfile.LargeZipFile, RuntimeError, NotImplementedError, OSError, EOFError, zlib.error)
TITLE_LIMIT = 80
CREATOR_LIMIT = 80
DESCRIPTION_LIMIT = 500
MAX_TAGS = 8
TAG_LIMIT = 30
SLUG_LIMIT = 48
TOOL_LIMIT = 2 * 1024 * 1024
TOOL_UNPACKED_LIMIT = 4 * 1024 * 1024
TOOL_SOURCE_LIMIT = 256 * 1024
TOOL_LOGO_LIMIT = 16 * 1024
TOOL_WASM_LIMIT = 1024 * 1024
TOOL_WASM_FILES = 4
TOOL_ENTRY_LIMIT = 16
TOOL_KEY = "tools-2026-12"
TOOL_FILES = frozenset({"tool.json", "main.js", "logo.svg", "README.md", "LICENSE", "LICENSE.txt", "signature.json"})
TOOL_SOURCE_FOLDERS = ("src", "wasm")

INDEX_FORMAT = "absentmotion-community"
INDEX_VERSION = 2

KIND_FOLDERS = {
    "bundles": "bundle",
    "presets": "preset",
    "effects": "effect",
    "brushes": "brush",
    "tools": "tool",
    "themes": "theme",
}
REQUIRED_READMES = (
    "README.md",
    "bundles/README.md",
    "presets/README.md",
    "effects/README.md",
    "brushes/README.md",
    "tools/README.md",
    "themes/README.md",
)
LAYER_TAGS = frozenset({
    "shape",
    "text",
    "drawing",
    "embedScene",
    "camera",
    "audio",
    "nullobj",
    "model",
    "light",
})
BUNDLE_DETAILS = (
    "title",
    "description",
    "tags",
    "creator",
    "madeWith",
    "width",
    "height",
    "fps",
    "lengthMs",
    "thumbnailMs",
    "effects",
    "licence",
)
PRESET_DETAILS = (
    "title",
    "description",
    "tags",
    "creator",
)
INDEX_FIELDS = (
    "kind",
    "name",
    "title",
    "creator",
    "description",
    "tags",
    "added",
    "file",
    "bytes",
    "sha256",
    "thumbnail",
    "width",
    "height",
    "lengthMs",
    "minVersion",
    "credit",
    "contents",
    "cover",
    "official",
    "logo",
)

REPO_PATH_PATTERN = re.compile(r"^[A-Za-z0-9._/-]+$")
SLUG_PATTERN = re.compile(r"^[a-z0-9-]{1,48}$")
EFFECT_ID_PATTERN = re.compile(r"^[a-z0-9-]{1,40}$")
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
TOOL_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
TOOL_WASM_PATTERN = re.compile(r"^[A-Za-z0-9_-][A-Za-z0-9._-]{0,58}\.wasm$")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:\d{2}Z)?$")


class Rejected(Exception):
    pass


def is_non_bool_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:SLUG_LIMIT].strip("-") or "item"


def unique_slug(parent_dir, title):
    base = slugify(title)
    if not (parent_dir / base).exists():
        return base
    number = 2
    while True:
        suffix = f"-{number}"
        prefix = base[: SLUG_LIMIT - len(suffix)].rstrip("-") or "item"
        candidate = f"{prefix}{suffix}"
        if not (parent_dir / candidate).exists():
            return candidate
        number += 1


def parse_tags_argument(raw_tags):
    if raw_tags is None:
        return None
    tags = [part.strip() for part in raw_tags.split(",") if part.strip()]
    if not tags:
        return None
    if len(tags) > MAX_TAGS:
        raise Rejected(f"too many tags ({len(tags)}); the limit is {MAX_TAGS}")
    for tag in tags:
        if len(tag) > TAG_LIMIT:
            raise Rejected(f"tag {tag!r} is longer than {TAG_LIMIT} characters")
    return tags


def validate_repo_path(value, expected_prefix):
    if not isinstance(value, str) or not value:
        return "must be a non-empty string"
    if not REPO_PATH_PATTERN.fullmatch(value):
        return f"contains invalid characters: {value!r}"
    if value.startswith("/") or value.endswith("/"):
        return f"must not start or end with '/': {value!r}"
    if "//" in value:
        return f"must not contain '//': {value!r}"
    segments = value.split("/")
    if any(segment in ("", ".", "..") for segment in segments):
        return f"contains invalid path segment: {value!r}"
    if not value.startswith(expected_prefix):
        return f"must start with {expected_prefix!r}: {value!r}"
    return None


def is_webp(data):
    return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"


def webp_info(data):
    if not is_webp(data):
        return None
    width = height = None
    frames = duration = 0
    pos, end = 12, min(len(data), 8 + int.from_bytes(data[4:8], "little"))
    while pos + 8 <= end:
        kind, size = data[pos:pos + 4], int.from_bytes(data[pos + 4:pos + 8], "little")
        body = data[pos + 8:pos + 8 + size]
        if len(body) < size:
            return None
        if kind == b"VP8X" and size >= 10:
            width, height = 1 + int.from_bytes(body[4:7], "little"), 1 + int.from_bytes(body[7:10], "little")
        elif kind == b"ANMF" and size >= 16:
            frames += 1
            duration += int.from_bytes(body[12:15], "little")
        elif kind == b"VP8 " and size >= 10 and width is None:
            width, height = int.from_bytes(body[6:8], "little") & 0x3FFF, int.from_bytes(body[8:10], "little") & 0x3FFF
        elif kind == b"VP8L" and size >= 5 and width is None:
            bits = int.from_bytes(body[1:5], "little")
            width, height = (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        pos += 8 + size + (size & 1)
    return None if width is None else (width, height, max(frames, 1), duration)


def effect_picture_names(effect_id):
    return f"{effect_id}.webp", f"{effect_id}.hero.webp"


def check_effect_picture(path, hero):
    label = f"thumbs/{path.name}"
    if not path.is_file():
        raise Rejected(f"missing thumbnail {label}")
    limit = EFFECT_HERO_LIMIT if hero else EFFECT_THUMB_LIMIT
    size = path.stat().st_size
    if size > limit:
        raise Rejected(f"{label} is {size / 1024:.0f} KB; the limit is {limit // 1024} KB")
    info = webp_info(path.read_bytes())
    if info is None:
        raise Rejected(f"{label} is not a WebP picture")
    dimensions, frames, duration = info[:2], info[2], info[3]
    if hero and frames > 1:
        raise Rejected(f"{label} is animated; the large thumbnail is a still picture")
    if frames > EFFECT_THUMB_FRAMES or duration > EFFECT_THUMB_MS:
        raise Rejected(f"{label} has {frames} frames over {duration} ms; the limit is {EFFECT_THUMB_FRAMES} frames and {EFFECT_THUMB_MS} ms")
    side = EFFECT_HERO_SIDE if hero else EFFECT_THUMB_SIDE
    if tuple(dimensions) != (side, side):
        raise Rejected(f"{label} is {dimensions[0]}x{dimensions[1]}; it must be {side}x{side}")


def check_effect_pictures(folder, effects):
    for effect in effects:
        for name, hero in zip(effect_picture_names(effect["id"]), (False, True)):
            check_effect_picture(folder / name, hero)


def read_bundle(path):
    if not path.is_file():
        raise Rejected(f"{path} is not a file")
    size = path.stat().st_size
    if size > BUNDLE_LIMIT:
        raise Rejected(f"{path.name} is {size / 1048576:.1f} MB; the limit is 20 MB")
    try:
        bundle = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise Rejected(f"{path.name} is not an AbsentMotion project file")
    try:
        with bundle:
            return read_bundle_entries(path, bundle, size)
    except ZIP_ERRORS as error:
        raise Rejected(f"{path.name} is damaged: {error}")


def read_bundle_entries(path, bundle, size):
    entries = bundle.infolist()
    names = {entry.filename for entry in entries}
    if "manifest.json" not in names or "project.xml" not in names:
        raise Rejected(f"{path.name} is not an AbsentMotion project file")
    if len(entries) > ENTRY_COUNT_LIMIT:
        raise Rejected(f"{path.name} has more than {ENTRY_COUNT_LIMIT} files")
    if sum(entry.file_size for entry in entries) > UNPACKED_LIMIT:
        raise Rejected(f"{path.name} unpacks to more than 2 GB")
    if bundle.getinfo("manifest.json").file_size > MANIFEST_LIMIT:
        raise Rejected(f"{path.name} has a damaged manifest")
    damaged = bundle.testzip()
    if damaged is not None:
        raise Rejected(f"{path.name} is damaged: {damaged} does not match its checksum")
    try:
        manifest = json.loads(bundle.read("manifest.json"))
    except (ValueError, UnicodeDecodeError):
        raise Rejected(f"{path.name} has a damaged manifest")
    if not isinstance(manifest, dict) or manifest.get("format") != "absentmotion-package":
        raise Rejected(f"{path.name} is not an AbsentMotion project file")
    community = manifest.get("community")
    if not isinstance(community, dict):
        raise Rejected(
            f"{path.name} is not a Community bundle: export it with Export > Project Bundle > Community bundle"
        )
    kind = community.get("kind")
    if kind not in (None, "project", "preset"):
        raise Rejected(f"{path.name} has an unknown kind {kind!r}")
    if kind == "preset":
        if "thumbnail" in community or "community/thumb.webp" in names:
            raise Rejected(f"{path.name} is a preset with a thumbnail; presets take no picture, the app draws the preset")
        if bundle.getinfo("project.xml").file_size > BUNDLE_LIMIT:
            raise Rejected(f"{path.name} scene is larger than 20 MB")
        if read_preset_scene(path.name, bundle.read("project.xml")).attrib.get("type") != "preset":
            raise Rejected(f"{path.name} is not a preset: its scene type is not preset")
        thumb_bytes = None
    else:
        thumbnail = community.get("thumbnail")
        if not isinstance(thumbnail, str) or not thumbnail or thumbnail not in names:
            raise Rejected(f"{path.name} has no thumbnail")
        if bundle.getinfo(thumbnail).file_size > THUMB_LIMIT:
            raise Rejected(f"{path.name} thumbnail is larger than 4 MB")
        thumb_bytes = bundle.read(thumbnail)
        if not thumb_bytes:
            raise Rejected(f"{path.name} has an empty thumbnail")
        if not is_webp(thumb_bytes):
            raise Rejected(f"{path.name} thumbnail is not a WebP picture")
    raw_title = community.get("title")
    if raw_title is None:
        raw_title = manifest.get("title")
    title = str(raw_title or "").strip()
    if not title:
        raise Rejected(f"{path.name} has no title")
    if len(title) > TITLE_LIMIT:
        raise Rejected(f"{path.name} title is longer than {TITLE_LIMIT} characters")

    details = {"title": title}
    for key in PRESET_DETAILS if kind == "preset" else BUNDLE_DETAILS:
        if key == "title":
            continue
        value = community.get(key)
        if value is None:
            continue
        if key == "creator":
            if not isinstance(value, str):
                raise Rejected(f"{path.name} creator must be a string")
            cleaned = value.strip()
            if len(cleaned) > CREATOR_LIMIT:
                raise Rejected(f"{path.name} creator is longer than {CREATOR_LIMIT} characters")
            if cleaned:
                details[key] = cleaned
        elif key == "description":
            if not isinstance(value, str):
                raise Rejected(f"{path.name} description must be a string")
            cleaned = value.strip()
            if len(cleaned) > DESCRIPTION_LIMIT:
                raise Rejected(f"{path.name} description is longer than {DESCRIPTION_LIMIT} characters")
            if cleaned:
                details[key] = cleaned
        elif key == "tags":
            if not isinstance(value, list) or not all(isinstance(tag, str) for tag in value):
                raise Rejected(f"{path.name} tags must be a list of strings")
            cleaned_tags = [tag.strip() for tag in value if tag.strip()]
            if len(cleaned_tags) > MAX_TAGS:
                raise Rejected(f"{path.name} has more than {MAX_TAGS} tags")
            for tag in cleaned_tags:
                if len(tag) > TAG_LIMIT:
                    raise Rejected(f"{path.name} tag {tag!r} is longer than {TAG_LIMIT} characters")
            if cleaned_tags:
                details[key] = cleaned_tags
        elif key in ("width", "height", "lengthMs"):
            if not is_non_bool_int(value) or value < 0:
                raise Rejected(f"{path.name} {key} must be a non-negative integer")
            details[key] = value
        else:
            details[key] = value

    sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    return ("preset" if kind == "preset" else "bundle"), details, thumb_bytes, size, sha256


def read_preset_scene(file_name, raw_bytes):
    try:
        root = ET.fromstring(raw_bytes)
    except ET.ParseError:
        raise Rejected(f"{file_name} is not valid XML")
    if root.tag != "scene":
        raise Rejected(f"{file_name} is not a layer preset: root tag must be <scene>")
    layers = sum(child.tag in LAYER_TAGS for child in root)
    if layers == 0:
        raise Rejected(f"{file_name} is not a layer preset: <scene> has no layer element")
    if layers > 1:
        raise Rejected(f"{file_name} is not a layer preset: <scene> has {layers} layers, a preset has one")
    return root


def read_preset(path):
    if not path.is_file():
        raise Rejected(f"{path} is not a file")
    size = path.stat().st_size
    if size > PRESET_LIMIT:
        raise Rejected(f"{path.name} is {size / 1048576:.1f} MB; the limit is 1 MB")
    raw_bytes = path.read_bytes()
    root = read_preset_scene(path.name, raw_bytes)
    title = (root.attrib.get("title") or "").strip()
    if not title:
        raise Rejected(f"{path.name} has no title attribute on <scene>")
    if len(title) > TITLE_LIMIT:
        raise Rejected(f"{path.name} title is longer than {TITLE_LIMIT} characters")

    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    return title, raw_bytes, size, sha256


def read_brush(path):
    if not path.is_file():
        raise Rejected(f"{path} is not a file")
    size = path.stat().st_size
    if size > BRUSH_LIMIT:
        raise Rejected(f"{path.name} is {size / 1048576:.1f} MB; the limit is 1 MB")
    raw_bytes = path.read_bytes()
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)) or not set(names) <= {"brush.json", "tip.png", "texture.png"}:
                raise Rejected(f"{path.name} may only hold brush.json, tip.png and texture.png")
            if "brush.json" not in names:
                raise Rejected(f"{path.name} has no brush.json")
            for name in names:
                if archive.getinfo(name).file_size > BRUSH_IMAGE_LIMIT:
                    raise Rejected(f"{path.name}: {name} is larger than 512 KB")
            if archive.testzip() is not None:
                raise Rejected(f"{path.name} is damaged")
            details = json.loads(archive.read("brush.json"))
            pictures = {name: archive.read(name) for name in names if name.endswith(".png")}
    except ZIP_ERRORS as error:
        raise Rejected(f"{path.name} is not a brush file ({error})")
    except (ValueError, UnicodeDecodeError) as error:
        raise Rejected(f"{path.name}: brush.json is not valid JSON ({error})")
    if not isinstance(details, dict) or details.get("format") != "absentmotion-brush" or details.get("version") != 1:
        raise Rejected(f"{path.name}: brush.json must have format absentmotion-brush and version 1")
    title = details.get("name")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > TITLE_LIMIT:
        raise Rejected(f"{path.name}: name must be 1 to {TITLE_LIMIT} characters")
    creator = details.get("creator", "")
    if not isinstance(creator, str) or len(creator) > CREATOR_LIMIT:
        raise Rejected(f"{path.name}: creator must be text of at most {CREATOR_LIMIT} characters")
    for key, value in details.items():
        if key in ("format", "version", "name", "creator"):
            continue
        if key not in BRUSH_NUMBERS:
            raise Rejected(f"{path.name}: unknown brush setting {key!r}")
        low, high = BRUSH_NUMBERS[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
            raise Rejected(f"{path.name}: {key} must be a number from {low:g} to {high:g}")
    for name, data in pictures.items():
        if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
            raise Rejected(f"{path.name}: {name} is not a PNG picture")
        width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        if not (1 <= width <= BRUSH_IMAGE_SIDE and 1 <= height <= BRUSH_IMAGE_SIDE):
            raise Rejected(f"{path.name}: {name} must be at most {BRUSH_IMAGE_SIDE} x {BRUSH_IMAGE_SIDE} pixels")
    return title.strip(), creator.strip(), raw_bytes, size, hashlib.sha256(raw_bytes).hexdigest()


def add_brush(path, root=ROOT, creator=None, description=None, tags=None, title=None):
    brush_title, brush_creator, raw_bytes, size, sha256 = read_brush(path)
    clean_title = (title or brush_title).strip()
    if not clean_title or len(clean_title) > TITLE_LIMIT:
        raise Rejected(f"title must be 1 to {TITLE_LIMIT} characters")
    clean_creator = (creator if creator is not None else brush_creator).strip()
    if len(clean_creator) > CREATOR_LIMIT:
        raise Rejected(f"creator is longer than {CREATOR_LIMIT} characters")
    clean_description = (description or "").strip()
    if len(clean_description) > DESCRIPTION_LIMIT:
        raise Rejected(f"description is longer than {DESCRIPTION_LIMIT} characters")
    clean_tags = parse_tags_argument(tags)
    brushes_dir = root / "brushes"
    brushes_dir.mkdir(parents=True, exist_ok=True)
    name = unique_slug(brushes_dir, clean_title)
    folder = brushes_dir / name
    folder.mkdir(parents=True)
    item_rel = f"brushes/{name}/{name}.ambrush"
    (root / item_rel).write_bytes(raw_bytes)
    info = {"kind": "brush", "name": name, "title": clean_title}
    if clean_creator:
        info["creator"] = clean_creator
    if clean_description:
        info["description"] = clean_description
    if clean_tags:
        info["tags"] = clean_tags
    info["added"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    info["file"] = item_rel
    info["bytes"] = size
    info["sha256"] = sha256
    (folder / "item.json").write_text(json.dumps(info, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    rebuild_index(root)
    return f"brushes/{name}"


def theme_colours(path, data, where):
    found = 0
    for key, value in data.items():
        if key in THEME_DEVICES and where == "":
            if not isinstance(value, dict):
                raise Rejected(f"{path.name}: {key} must be an object of colours")
            found += theme_colours(path, value, f"{key}.")
            continue
        if key == "name" and where == "":
            continue
        if key not in THEME_COLOURS:
            raise Rejected(f"{path.name}: unknown theme colour {where}{key!r}")
        if not isinstance(value, str) or not THEME_COLOUR_PATTERN.fullmatch(value):
            raise Rejected(f"{path.name}: {where}{key} must be a colour like #RRGGBB or #AARRGGBB")
        found += 1
    return found


def read_theme(path):
    if not path.is_file():
        raise Rejected(f"{path} is not a file")
    size = path.stat().st_size
    if not 0 < size <= THEME_LIMIT:
        raise Rejected(f"{path.name} is {size} bytes; a theme must be 1 byte to 64 KB")
    raw_bytes = path.read_bytes()
    try:
        data = json.loads(raw_bytes.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError) as error:
        raise Rejected(f"{path.name} is not valid JSON ({error})")
    if not isinstance(data, dict):
        raise Rejected(f"{path.name}: a theme must be a JSON object")
    title = data.get("name", "")
    if not isinstance(title, str) or len(title.strip()) > THEME_NAME_LIMIT:
        raise Rejected(f"{path.name}: name must be text of at most {THEME_NAME_LIMIT} characters")
    if theme_colours(path, data, "") == 0:
        raise Rejected(f"{path.name}: a theme needs at least one colour")
    return title.strip(), raw_bytes, size, hashlib.sha256(raw_bytes).hexdigest()


def is_theme_file(path):
    try:
        data = json.loads(path.read_bytes().decode("utf-8-sig"))
    except (OSError, ValueError, UnicodeDecodeError):
        return False
    return isinstance(data, dict) and "id" not in data and "sksl" not in data and any(key in THEME_COLOURS or key in THEME_DEVICES for key in data)


def add_theme(path, root=ROOT, creator=None, description=None, tags=None, title=None):
    theme_title, raw_bytes, size, sha256 = read_theme(path)
    clean_title = (title or theme_title).strip()
    if not clean_title or len(clean_title) > TITLE_LIMIT:
        raise Rejected(f"title must be 1 to {TITLE_LIMIT} characters (give --title when the theme has no name)")
    clean_creator = (creator or "").strip()
    if len(clean_creator) > CREATOR_LIMIT:
        raise Rejected(f"creator is longer than {CREATOR_LIMIT} characters")
    clean_description = (description or "").strip()
    if len(clean_description) > DESCRIPTION_LIMIT:
        raise Rejected(f"description is longer than {DESCRIPTION_LIMIT} characters")
    clean_tags = parse_tags_argument(tags)
    themes_dir = root / "themes"
    themes_dir.mkdir(parents=True, exist_ok=True)
    name = unique_slug(themes_dir, clean_title)
    folder = themes_dir / name
    folder.mkdir(parents=True)
    item_rel = f"themes/{name}/{name}.json"
    (root / item_rel).write_bytes(raw_bytes)
    info = {"kind": "theme", "name": name, "title": clean_title}
    if clean_creator:
        info["creator"] = clean_creator
    if clean_description:
        info["description"] = clean_description
    if clean_tags:
        info["tags"] = clean_tags
    info["added"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    info["file"] = item_rel
    info["bytes"] = size
    info["sha256"] = sha256
    (folder / "item.json").write_text(json.dumps(info, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    rebuild_index(root)
    return f"themes/{name}"


@functools.lru_cache(maxsize=None)
def java_path():
    found = shutil.which("java")
    if found is None:
        print("warning: java is not on PATH, so tool signatures are not checked", file=sys.stderr)
    return found


@functools.lru_cache(maxsize=None)
def signature_problem(path, sha256):
    if java_path() is None:
        return None
    result = subprocess.run([java_path(), str(SCRIPTS / "ToolVerify.java"), "verify", path], capture_output=True, text=True)
    return None if result.returncode == 0 else (result.stdout + result.stderr).strip() or "not signed"


def read_tool_files(path):
    if not path.is_file():
        raise Rejected(f"{path} is not a file")
    size = path.stat().st_size
    if size > TOOL_LIMIT:
        raise Rejected(f"{path.name} is {size / 1048576:.1f} MB; the limit is 2 MB")
    raw_bytes = path.read_bytes()
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            names = [entry.filename for entry in entries]
            if len(entries) > TOOL_ENTRY_LIMIT or len({name.lower() for name in names}) != len(names):
                raise Rejected(f"{path.name} has more than {TOOL_ENTRY_LIMIT} files or the same name twice")
            for entry in entries:
                if ".." in entry.filename or not (entry.filename in TOOL_FILES or TOOL_WASM_PATTERN.fullmatch(entry.filename)):
                    raise Rejected(f"{path.name} may only hold tool.json, main.js, logo.svg, README.md, LICENSE, LICENSE.txt, .wasm files and signature.json, side by side: {entry.filename!r}")
                if entry.flag_bits & 1 or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) or (entry.external_attr >> 16) & 0xF000 not in (0, 0x8000):
                    raise Rejected(f"{path.name}: {entry.filename} is not a plain stored or deflated file")
            if sum(entry.file_size for entry in entries) > TOOL_UNPACKED_LIMIT:
                raise Rejected(f"{path.name} unpacks to more than 4 MB")
            if archive.testzip() is not None:
                raise Rejected(f"{path.name} is damaged")
            files = {name: archive.read(name) for name in names}
    except ZIP_ERRORS as error:
        raise Rejected(f"{path.name} is not a tool package ({error})")
    for need in ("tool.json", "main.js", "logo.svg"):
        if need not in files:
            raise Rejected(f"{path.name} has no {need}")
    wasm = [data for name, data in files.items() if name.endswith(".wasm")]
    if len(wasm) > TOOL_WASM_FILES or any(len(data) > TOOL_WASM_LIMIT for data in wasm):
        raise Rejected(f"{path.name} may hold at most {TOOL_WASM_FILES} .wasm files of at most 1 MB each")
    if len(files["main.js"]) > TOOL_SOURCE_LIMIT or len(files["logo.svg"]) > TOOL_LOGO_LIMIT:
        raise Rejected(f"{path.name}: main.js must be at most 256 KB and logo.svg at most 16 KB")
    return files, raw_bytes, size


def package_hash(files):
    listing = "AbsentMotion tool v2\n" + "".join(f"{name}\t{len(data)}\t{hashlib.sha256(data).hexdigest()}\n" for name, data in sorted(files.items()) if name != "signature.json")
    return hashlib.sha256(listing.encode("utf-8")).hexdigest()


def read_tool(path):
    files, raw_bytes, size = read_tool_files(path)
    try:
        manifest = json.loads(files["tool.json"])
        signature = json.loads(files["signature.json"]) if "signature.json" in files else None
    except (ValueError, UnicodeDecodeError) as error:
        raise Rejected(f"{path.name}: tool.json or signature.json is not valid JSON ({error})")
    if not isinstance(manifest, dict) or manifest.get("api") != 2:
        raise Rejected(f"{path.name}: tool.json must be an object with api 2")
    if not isinstance(manifest.get("id"), str) or not TOOL_ID_PATTERN.fullmatch(manifest["id"]):
        raise Rejected(f"{path.name}: id in tool.json must be 1 to 64 lowercase letters, digits, dots, dashes or underscores")
    for key, limit in (("name", 40), ("creator", 40), ("description", 300)):
        value = manifest.get(key)
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
            raise Rejected(f"{path.name}: {key} in tool.json must be 1 to {limit} characters")
    if not is_non_bool_int(manifest.get("version")) or not 1 <= manifest["version"] <= 999_999_999:
        raise Rejected(f"{path.name}: version in tool.json must be a whole number from 1 to 999999999")
    if not is_non_bool_int(manifest.get("minVersion")) or manifest["minVersion"] < 1:
        raise Rejected(f"{path.name}: minVersion in tool.json must be a positive integer (the AbsentMotion versionCode the tool needs)")
    if manifest.get("logo") != "logo.svg":
        raise Rejected(f"{path.name}: logo in tool.json must be logo.svg")
    if not isinstance(signature, dict) or signature.get("key") != TOOL_KEY or not isinstance(signature.get("signature"), str):
        raise Rejected(f"{path.name} is not signed by AbsentMotion: it needs a signature.json with key {TOOL_KEY}")
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    problem = signature_problem(str(path.resolve()), sha256)
    if problem:
        raise Rejected(f"{path.name} is not signed by AbsentMotion ({problem})")
    return manifest, files, raw_bytes, size, sha256


def add_tool(path, root=ROOT, creator=None, description=None, tags=None, title=None):
    manifest, files, raw_bytes, size, sha256 = read_tool(path)
    clean_title = (title or manifest["name"]).strip()
    if not clean_title or len(clean_title) > TITLE_LIMIT:
        raise Rejected(f"title must be 1 to {TITLE_LIMIT} characters")
    clean_creator = (creator if creator is not None else manifest["creator"]).strip()
    if len(clean_creator) > CREATOR_LIMIT:
        raise Rejected(f"creator is longer than {CREATOR_LIMIT} characters")
    clean_description = (description if description is not None else manifest["description"]).strip()
    if len(clean_description) > DESCRIPTION_LIMIT:
        raise Rejected(f"description is longer than {DESCRIPTION_LIMIT} characters")
    clean_tags = parse_tags_argument(tags)
    name = slugify(manifest["id"])
    folder = root / "tools" / name
    if (folder / "item.json").exists():
        raise Rejected(f"{path.name}: tools/{name} already has a tool; to update it, delete tools/{name}/item.json and add the new package")
    folder.mkdir(parents=True, exist_ok=True)
    item_rel = f"tools/{name}/{name}.amtool"
    (root / item_rel).write_bytes(raw_bytes)
    (folder / "logo.svg").write_bytes(files["logo.svg"])
    info = {"kind": "tool", "name": name, "title": clean_title}
    if clean_creator:
        info["creator"] = clean_creator
    if clean_description:
        info["description"] = clean_description
    if clean_tags:
        info["tags"] = clean_tags
    info["added"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    info["file"] = item_rel
    info["bytes"] = size
    info["sha256"] = sha256
    info["minVersion"] = manifest["minVersion"]
    info["logo"] = f"tools/{name}/logo.svg"
    (folder / "item.json").write_text(json.dumps(info, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    rebuild_index(root)
    return f"tools/{name}"


def load_revoked(root=ROOT):
    path = root / "revoked-tools.json"
    if not path.is_file():
        return None
    revoked = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(revoked, list) or not all(isinstance(value, str) and SHA256_PATTERN.fullmatch(value) for value in revoked) or len(set(revoked)) != len(revoked):
        raise ValueError("revoked-tools.json must be a list of different package hashes, 64 lowercase hex characters each")
    return revoked


def revoke_tool(target, root=ROOT):
    path = Path(target)
    value = package_hash(read_tool_files(path)[0]) if path.is_file() else target.strip().lower()
    if not SHA256_PATTERN.fullmatch(value):
        raise Rejected(f"{target}: expected a .amtool package or its package hash (64 hex characters)")
    revoked = load_revoked(root) or []
    if value not in revoked:
        revoked.append(value)
        (root / "revoked-tools.json").write_text(json.dumps(revoked, indent=1) + "\n", encoding="utf-8")
    rebuild_index(root)
    return value


CREDIT_LIMIT = 120


def creator_slug(author):
    text = (author or "").strip().lower()
    if not text:
        return "unknown"
    slug = re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:32].strip("-")
    return slug or "u" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


def effect_contents(effects, author, folder):
    slug = creator_slug(author)
    return [{"id": f"{slug}.{effect['id']}", "name": effect["name"].strip(), "version": effect.get("version", 1),
             **({"minVersion": effect["minVersion"]} if "minVersion" in effect else {}),
             "thumbnail": f"{folder}thumbs/{effect_picture_names(effect['id'])[0]}", "hero": f"{folder}thumbs/{effect_picture_names(effect['id'])[1]}"}
            for effect in effects]


def check_effect(source, effect):
    if not isinstance(effect, dict):
        raise Rejected(f"{source} is not an effect object")
    effect_id = effect.get("id")
    if not isinstance(effect_id, str) or not EFFECT_ID_PATTERN.fullmatch(effect_id):
        raise Rejected(f"{source}: id must be 1 to 40 lowercase letters, digits or dashes")
    name = effect.get("name")
    if not isinstance(name, str) or not name.strip() or len(name) > TITLE_LIMIT:
        raise Rejected(f"{source}: name must be a non-empty string of at most {TITLE_LIMIT} characters")
    if not isinstance(effect.get("category"), str):
        raise Rejected(f"{source}: category must be a string")
    sksl = effect.get("sksl")
    if not isinstance(sksl, str) or "main(" not in sksl:
        raise Rejected(f"{source}: sksl must be a shader with a main function")
    if len(sksl.encode("utf-8")) > EFFECT_SKSL_LIMIT:
        raise Rejected(f"{source}: sksl is larger than 64 KB")
    params = effect.get("params")
    if not isinstance(params, list) or len(params) > EFFECT_PARAM_LIMIT:
        raise Rejected(f"{source}: params must be a list of at most {EFFECT_PARAM_LIMIT} settings")
    seen = set()
    for param in params:
        if not isinstance(param, dict) or not isinstance(param.get("id"), str) or param.get("type") not in EFFECT_PARAM_TYPES:
            raise Rejected(f"{source}: every setting needs an id and a type ({', '.join(sorted(EFFECT_PARAM_TYPES))})")
        if param["id"] in seen:
            raise Rejected(f"{source}: setting {param['id']!r} appears twice")
        seen.add(param["id"])
        if param["type"] == "choice":
            options = param.get("options")
            if not isinstance(options, list) or not options or not is_non_bool_int(param.get("default")) or not 0 <= param["default"] < len(options):
                raise Rejected(f"{source}: choice {param['id']!r} needs options and a default index")
    if "version" in effect and (not is_non_bool_int(effect["version"]) or effect["version"] < 1):
        raise Rejected(f"{source}: version must be a positive integer")
    if "minVersion" in effect and (not is_non_bool_int(effect["minVersion"]) or effect["minVersion"] < 1):
        raise Rejected(f"{source}: minVersion must be a positive integer (the AbsentMotion versionCode the effect needs)")
    passes = effect.get("passes", [])
    if not isinstance(passes, list) or len(passes) > 8 or any(not isinstance(p, dict) or len(str(p.get("sksl", "")).encode("utf-8")) > EFFECT_SKSL_LIMIT for p in passes):
        raise Rejected(f"{source}: passes must be a list of at most 8 passes, each shader at most 64 KB")
    return effect


def read_effects(path, official=False):
    byte_limit = OFFICIAL_EFFECT_LIMIT if official else EFFECT_LIMIT
    pack_limit = OFFICIAL_PACK_LIMIT if official else EFFECT_PACK_LIMIT
    if not path.is_file():
        raise Rejected(f"{path} is not a file")
    size = path.stat().st_size
    if size > byte_limit:
        raise Rejected(f"{path.name} is {size / 1024:.0f} KB; the limit is {byte_limit // 1024} KB")
    raw_bytes = path.read_bytes()
    suffix = path.suffix.lower()
    effects = []
    if suffix == ".json":
        try:
            effects.append(check_effect(path.name, json.loads(raw_bytes.decode("utf-8"))))
        except (ValueError, UnicodeDecodeError) as error:
            raise Rejected(f"{path.name} is not valid JSON ({error})")
    elif suffix == ".abmfx":
        try:
            with zipfile.ZipFile(path) as pack:
                entries = [info for info in pack.infolist() if not info.is_dir() and "/" not in info.filename and info.filename.lower().endswith(".json")]
                if len(pack.infolist()) > max(ENTRY_COUNT_LIMIT, pack_limit + 1) or sum(info.file_size for info in entries) > 4 * byte_limit:
                    raise Rejected(f"{path.name} unpacks too large")
                if not entries:
                    raise Rejected(f"{path.name} has no effect .json files at its top level")
                if len(entries) > pack_limit:
                    raise Rejected(f"{path.name} has {len(entries)} effects; the limit is {pack_limit}")
                for info in entries:
                    try:
                        effects.append(check_effect(f"{path.name}/{info.filename}", json.loads(pack.read(info).decode("utf-8"))))
                    except (ValueError, UnicodeDecodeError) as error:
                        raise Rejected(f"{path.name}/{info.filename} is not valid JSON ({error})")
        except ZIP_ERRORS as error:
            raise Rejected(f"{path.name} is not a readable .abmfx pack ({error})")
    else:
        raise Rejected(f"{path.name}: effects are .abmfx packs or .json files")
    ids = [effect["id"] for effect in effects]
    if len(set(ids)) != len(ids):
        raise Rejected(f"{path.name} has two effects with the same id")
    return effects, raw_bytes, size, hashlib.sha256(raw_bytes).hexdigest()


def auto_cover(thumbs, effects):
    return max(effects, key=lambda effect: (thumbs / effect_picture_names(effect["id"])[0]).stat().st_size)["id"]


def add_effect(path, root=ROOT, creator=None, description=None, tags=None, title=None, credit=None, thumbs=None, official=False, cover=None, thumbnail=None):
    effects, raw_bytes, size, sha256 = read_effects(path, official)
    if thumbs is None:
        raise Rejected(f"{path.name}: effects need thumbnails; pass --thumbs with a folder holding <id>.webp and <id>.hero.webp for every effect")
    check_effect_pictures(thumbs, effects)
    if cover is not None and cover not in {effect["id"] for effect in effects}:
        raise Rejected(f"{path.name}: --cover {cover} is not an effect of this pack")
    if thumbnail is not None:
        thumb_bytes = thumbnail.read_bytes()
        if not thumb_bytes or len(thumb_bytes) > THUMB_LIMIT or not is_webp(thumb_bytes[:12]):
            raise Rejected(f"{thumbnail.name}: the pack picture must be a WebP of at most 4 MB")
    first = effects[0]
    authors = {(effect.get("author") or "").strip().lower() for effect in effects}
    if len(authors) > 1:
        raise Rejected(f"{path.name}: every effect in a pack needs the same author")
    if authors == {""}:
        raise Rejected(f"{path.name}: effects need an author (the creator name their folder uses)")
    clean_credit = (credit or "").strip()
    if len(clean_credit) > CREDIT_LIMIT:
        raise Rejected(f"credit is longer than {CREDIT_LIMIT} characters")
    contents = effect_contents(effects, first.get("author"), "effects/-/")
    taken = {entry["id"]: item for item, ids in effect_ids_in_repo(root).items() for entry in ids}
    for entry in contents:
        if entry["id"] in taken:
            raise Rejected(f"{path.name}: effect {entry['id']} is already in {taken[entry['id']]}; send it as an update of that item")
    clean_title = (title or (first["name"] if len(effects) == 1 else path.stem.replace("_", " ").replace("-", " "))).strip()
    if not clean_title or len(clean_title) > TITLE_LIMIT:
        raise Rejected(f"{path.name}: title must be 1 to {TITLE_LIMIT} characters (use --title for packs)")
    clean_creator = (creator if creator is not None else first.get("author") or "").strip()
    if len(clean_creator) > CREATOR_LIMIT:
        raise Rejected(f"creator is longer than {CREATOR_LIMIT} characters")
    clean_description = (description if description is not None else (first.get("description") or "" if len(effects) == 1 else "")).strip()
    if len(clean_description) > DESCRIPTION_LIMIT:
        raise Rejected(f"description is longer than {DESCRIPTION_LIMIT} characters")
    clean_tags = parse_tags_argument(tags)

    effects_dir = root / "effects"
    effects_dir.mkdir(parents=True, exist_ok=True)
    name = unique_slug(effects_dir, clean_title)
    folder = effects_dir / name
    folder.mkdir(parents=True)
    item_rel = f"effects/{name}/{name}{path.suffix.lower()}"
    (root / item_rel).write_bytes(raw_bytes)
    (folder / "thumbs").mkdir()
    for effect in effects:
        for picture in effect_picture_names(effect["id"]):
            shutil.copyfile(thumbs / picture, folder / "thumbs" / picture)

    info = {"kind": "effect", "name": name, "title": clean_title}
    if clean_creator:
        info["creator"] = clean_creator
    if clean_description:
        info["description"] = clean_description
    if clean_tags:
        info["tags"] = clean_tags
    info["added"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    info["file"] = item_rel
    info["bytes"] = size
    info["sha256"] = sha256
    if clean_credit:
        info["credit"] = clean_credit
    info["contents"] = effect_contents(effects, first.get("author"), f"effects/{name}/")
    if thumbnail is not None:
        (folder / "thumb.webp").write_bytes(thumb_bytes)
        info["thumbnail"] = f"effects/{name}/thumb.webp"
    if len(effects) > 1:
        cover_id = cover or auto_cover(thumbs, effects)
        info["cover"] = next(entry["id"] for entry, effect in zip(info["contents"], effects) if effect["id"] == cover_id)
    if official:
        info["official"] = True
    elif len(effects) > OLD_EFFECT_PACK_LIMIT:
        info["minVersion"] = max(BIG_PACK_VERSION, info.get("minVersion", 0))
    (folder / "item.json").write_text(json.dumps(info, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    rebuild_index(root)
    return f"effects/{name}"


def effect_ids_in_repo(root):
    found = {}
    effects_dir = root / "effects"
    if not effects_dir.is_dir():
        return found
    for item_dir in sorted(effects_dir.iterdir()):
        item_json = item_dir / "item.json"
        if item_dir.is_dir() and item_json.is_file():
            try:
                info = json.loads(item_json.read_text(encoding="utf-8"))
            except (OSError, ValueError, UnicodeDecodeError):
                continue
            contents = info.get("contents") if isinstance(info, dict) else None
            if isinstance(contents, list):
                found[f"effects/{item_dir.name}"] = [entry for entry in contents if isinstance(entry, dict) and isinstance(entry.get("id"), str)]
    return found


def add_bundle(path, root=ROOT):
    kind, details, thumb_bytes, size, sha256 = read_bundle(path)
    kind_dir_name = "presets" if kind == "preset" else "bundles"
    kind_dir = root / kind_dir_name
    kind_dir.mkdir(parents=True, exist_ok=True)
    name = unique_slug(kind_dir, details["title"])
    folder = kind_dir / name
    folder.mkdir(parents=True)

    item_rel = f"{kind_dir_name}/{name}/{name}.absproj"
    shutil.copyfile(path, root / item_rel)

    info = {
        "kind": kind,
        "name": name,
    }
    for key in BUNDLE_DETAILS:
        if key in details and details[key] is not None:
            info[key] = details[key]
    info["added"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    info["file"] = item_rel
    info["bytes"] = size
    info["sha256"] = sha256
    if thumb_bytes is not None:
        thumb_rel = f"bundles/{name}/thumb.webp"
        (root / thumb_rel).write_bytes(thumb_bytes)
        info["thumbnail"] = thumb_rel

    (folder / "item.json").write_text(json.dumps(info, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    rebuild_index(root)
    return f"{kind_dir_name}/{name}"


def add_preset(path, root=ROOT, creator=None, description=None, tags=None):
    clean_creator = creator.strip() if creator is not None else None
    if clean_creator is not None and len(clean_creator) > CREATOR_LIMIT:
        raise Rejected(f"creator is longer than {CREATOR_LIMIT} characters")
    clean_description = description.strip() if description is not None else None
    if clean_description is not None and len(clean_description) > DESCRIPTION_LIMIT:
        raise Rejected(f"description is longer than {DESCRIPTION_LIMIT} characters")
    clean_tags = parse_tags_argument(tags)

    title, xml_bytes, size, sha256 = read_preset(path)
    presets_dir = root / "presets"
    presets_dir.mkdir(parents=True, exist_ok=True)
    name = unique_slug(presets_dir, title)
    folder = presets_dir / name
    folder.mkdir(parents=True)

    item_rel = f"presets/{name}/{name}.xml"
    (root / item_rel).write_bytes(xml_bytes)

    info = {
        "kind": "preset",
        "name": name,
        "title": title,
    }
    if clean_creator:
        info["creator"] = clean_creator
    if clean_description:
        info["description"] = clean_description
    if clean_tags:
        info["tags"] = clean_tags
    info["added"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    info["file"] = item_rel
    info["bytes"] = size
    info["sha256"] = sha256

    (folder / "item.json").write_text(json.dumps(info, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    rebuild_index(root)
    return f"presets/{name}"


def add_item(path, root=ROOT, creator=None, description=None, tags=None, title=None, credit=None, thumbs=None, official=False, cover=None, thumbnail=None):
    suffix = path.suffix.lower()
    if suffix == ".absproj":
        if creator is not None or description is not None or tags is not None or title is not None or credit is not None or thumbs is not None:
            raise Rejected(f"{path.name}: --creator, --description, --tags and --title only apply to .xml presets and effects")
        return add_bundle(path, root)
    if suffix == ".xml":
        if title is not None or credit is not None or thumbs is not None:
            raise Rejected(f"{path.name}: --title, --credit and --thumbs only apply to effects")
        return add_preset(path, root, creator=creator, description=description, tags=tags)
    if suffix == ".json" and is_theme_file(path):
        if credit is not None or thumbs is not None or official or cover is not None or thumbnail is not None:
            raise Rejected(f"{path.name}: --credit, --thumbs, --official, --cover and --thumbnail do not apply to themes")
        return add_theme(path, root, creator=creator, description=description, tags=tags, title=title)
    if suffix in (".abmfx", ".json"):
        return add_effect(path, root, creator=creator, description=description, tags=tags, title=title, credit=credit, thumbs=thumbs, official=official, cover=cover, thumbnail=thumbnail)
    if suffix == ".ambrush":
        if credit is not None or thumbs is not None or official or cover is not None or thumbnail is not None:
            raise Rejected(f"{path.name}: --credit, --thumbs, --official, --cover and --thumbnail do not apply to brushes")
        return add_brush(path, root, creator=creator, description=description, tags=tags, title=title)
    if suffix == ".amtool":
        if credit is not None or thumbs is not None or official or cover is not None or thumbnail is not None:
            raise Rejected(f"{path.name}: --credit, --thumbs, --official, --cover and --thumbnail do not apply to tools")
        return add_tool(path, root, creator=creator, description=description, tags=tags, title=title)
    raise Rejected(f"{path.name}: expected a .absproj bundle, an .xml preset, an .abmfx or .json effect, an .ambrush brush, an .amtool tool, or a .json theme")


def build_index_data(root=ROOT):
    entries = []
    for kind_dir_name, expected_kind in KIND_FOLDERS.items():
        kind_dir = root / kind_dir_name
        if not kind_dir.is_dir():
            continue
        for item_dir in sorted(kind_dir.iterdir()):
            if not item_dir.is_dir():
                continue
            item_json = item_dir / "item.json"
            if not item_json.is_file():
                continue
            info = json.loads(item_json.read_text(encoding="utf-8"))
            if not isinstance(info, dict):
                raise ValueError(f"{kind_dir_name}/{item_dir.name}/item.json must be a JSON object")
            entry = {key: info[key] for key in INDEX_FIELDS if key in info}
            if "kind" not in entry:
                entry["kind"] = expected_kind
            if "name" not in entry:
                entry["name"] = item_dir.name
            entries.append(entry)
    entries.sort(key=lambda entry: (entry.get("added", ""), entry.get("name", ""), entry.get("kind", "")), reverse=True)
    data = {
        "format": INDEX_FORMAT,
        "version": INDEX_VERSION,
        "items": entries,
    }
    revoked = load_revoked(root)
    if revoked is not None:
        data["revokedTools"] = revoked
    return data


def render_index(root=ROOT):
    return json.dumps(build_index_data(root), indent=1, ensure_ascii=False) + "\n"


def render_packs(index_text):
    packs = {item["name"]: item["sha256"] for item in json.loads(index_text)["items"] if item.get("official") is True}
    return json.dumps({"packs": packs}, separators=(",", ":"), sort_keys=True) + "\n"


def rebuild_index(root=ROOT):
    text = render_index(root)
    (root / "index.json").write_text(text, encoding="utf-8")
    (root / "packs.json").write_text(render_packs(text), encoding="utf-8")


def check_item_metadata(info, expected_kind, folder_prefix, problems):
    if info.get("kind") != expected_kind:
        problems.append(f"{folder_prefix}item.json: kind must be {expected_kind!r}")
    name = folder_prefix.rstrip("/").split("/")[-1]
    if info.get("name") != name:
        problems.append(f"{folder_prefix}item.json: name must be {name!r}")

    title = info.get("title")
    if not isinstance(title, str) or not title.strip():
        problems.append(f"{folder_prefix}item.json: title must be a non-empty string")
    elif len(title) > TITLE_LIMIT:
        problems.append(f"{folder_prefix}item.json: title exceeds {TITLE_LIMIT} characters")

    if "creator" in info:
        creator = info["creator"]
        if not isinstance(creator, str):
            problems.append(f"{folder_prefix}item.json: creator must be a string")
        elif len(creator) > CREATOR_LIMIT:
            problems.append(f"{folder_prefix}item.json: creator exceeds {CREATOR_LIMIT} characters")

    if "description" in info:
        description = info["description"]
        if not isinstance(description, str):
            problems.append(f"{folder_prefix}item.json: description must be a string")
        elif len(description) > DESCRIPTION_LIMIT:
            problems.append(f"{folder_prefix}item.json: description exceeds {DESCRIPTION_LIMIT} characters")

    if "tags" in info:
        tags = info["tags"]
        if not isinstance(tags, list):
            problems.append(f"{folder_prefix}item.json: tags must be a list")
        else:
            if len(tags) > MAX_TAGS:
                problems.append(f"{folder_prefix}item.json: tags exceeds {MAX_TAGS} items")
            for tag in tags:
                if not isinstance(tag, str) or not tag.strip():
                    problems.append(f"{folder_prefix}item.json: every tag must be a non-empty string")
                elif len(tag) > TAG_LIMIT:
                    problems.append(f"{folder_prefix}item.json: tag {tag!r} exceeds {TAG_LIMIT} characters")

    added = info.get("added")
    if not isinstance(added, str) or not DATE_PATTERN.fullmatch(added):
        problems.append(f"{folder_prefix}item.json: added must be YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ")
    else:
        try:
            datetime.strptime(added, "%Y-%m-%dT%H:%M:%SZ" if "T" in added else "%Y-%m-%d")
        except ValueError:
            problems.append(f"{folder_prefix}item.json: added is not a valid calendar date: {added!r}")

    if "minVersion" in info:
        min_version = info["minVersion"]
        if not is_non_bool_int(min_version) or min_version < 1:
            problems.append(f"{folder_prefix}item.json: minVersion must be a positive integer")

    if "cover" in info and (expected_kind != "effect" or info["cover"] not in {entry.get("id") for entry in info.get("contents") or [] if isinstance(entry, dict)}):
        problems.append(f"{folder_prefix}item.json: cover must be the id of one of the pack's effects")

    if "logo" in info and expected_kind != "tool":
        problems.append(f"{folder_prefix}item.json: logo is only allowed for tools")

    if expected_kind in ("preset", "effect", "brush", "tool", "theme"):
        for key in ("width", "height", "lengthMs"):
            if key in info:
                problems.append(f"{folder_prefix}item.json: {key} is only allowed for bundles")
    elif expected_kind == "bundle":
        for key in ("width", "height", "lengthMs"):
            if key in info and (not is_non_bool_int(info[key]) or info[key] < 0):
                problems.append(f"{folder_prefix}item.json: {key} must be a non-negative integer")


def check_item_folder(root, kind_dir_name, expected_kind, folder, problems):
    name = folder.name
    folder_prefix = f"{kind_dir_name}/{name}/"
    if not SLUG_PATTERN.fullmatch(name) or name.startswith("-") or name.endswith("-"):
        problems.append(f"{folder_prefix}: folder name must be lowercase [a-z0-9-] slug up to {SLUG_LIMIT} characters")

    item_json_path = folder / "item.json"
    if not item_json_path.is_file():
        problems.append(f"{folder_prefix}: missing item.json")
        return

    try:
        info = json.loads(item_json_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError) as error:
        problems.append(f"{folder_prefix}item.json: invalid JSON ({error})")
        return
    if not isinstance(info, dict):
        problems.append(f"{folder_prefix}item.json: must be a JSON object")
        return

    check_item_metadata(info, expected_kind, folder_prefix, problems)

    file_rel = info.get("file")
    preset_bundle = expected_kind == "preset" and isinstance(file_rel, str) and file_rel.endswith(".absproj")
    limit = (OFFICIAL_EFFECT_LIMIT if info.get("official") is True else EFFECT_LIMIT) if expected_kind == "effect" else PRESET_LIMIT if expected_kind == "preset" and not preset_bundle else BRUSH_LIMIT if expected_kind == "brush" else THEME_LIMIT if expected_kind == "theme" else TOOL_LIMIT if expected_kind == "tool" else BUNDLE_LIMIT

    recorded_bytes = info.get("bytes")
    if not is_non_bool_int(recorded_bytes) or recorded_bytes < 0:
        problems.append(f"{folder_prefix}item.json: bytes must be a non-negative integer")
        recorded_bytes = None
    elif recorded_bytes > limit:
        problems.append(f"{folder_prefix}item.json: bytes exceeds {f'{limit >> 20} MB' if limit >= 1 << 20 else f'{limit >> 10} KB'} limit")

    recorded_sha = info.get("sha256")
    if not isinstance(recorded_sha, str) or not SHA256_PATTERN.fullmatch(recorded_sha):
        problems.append(f"{folder_prefix}item.json: sha256 must be 64 lowercase hex characters")
        recorded_sha = None

    item_file_name = None
    effect_pictures = set()
    path_error = validate_repo_path(file_rel, folder_prefix)
    if path_error:
        problems.append(f"{folder_prefix}item.json: invalid file path ({path_error})")
    else:
        if expected_kind == "bundle" and file_rel != f"{folder_prefix}{name}.absproj":
            problems.append(f"{folder_prefix}item.json: bundle file must be {folder_prefix}{name}.absproj")
        elif expected_kind == "preset" and file_rel not in (f"{folder_prefix}{name}.xml", f"{folder_prefix}{name}.absproj"):
            problems.append(
                f"{folder_prefix}item.json: preset file must be {folder_prefix}{name}.xml or {folder_prefix}{name}.absproj"
            )
        elif expected_kind == "effect" and file_rel not in (f"{folder_prefix}{name}.abmfx", f"{folder_prefix}{name}.json"):
            problems.append(f"{folder_prefix}item.json: effect file must be {folder_prefix}{name}.abmfx or {folder_prefix}{name}.json")
        elif expected_kind == "brush" and file_rel != f"{folder_prefix}{name}.ambrush":
            problems.append(f"{folder_prefix}item.json: brush file must be {folder_prefix}{name}.ambrush")
        elif expected_kind == "tool" and file_rel != f"{folder_prefix}{name}.amtool":
            problems.append(f"{folder_prefix}item.json: tool file must be {folder_prefix}{name}.amtool")
        elif expected_kind == "theme" and file_rel != f"{folder_prefix}{name}.json":
            problems.append(f"{folder_prefix}item.json: theme file must be {folder_prefix}{name}.json")

        target_file = root / file_rel
        if target_file.parent == folder:
            item_file_name = target_file.name
        else:
            problems.append(f"{folder_prefix}item.json: file must be directly inside {folder_prefix}")

        if not target_file.is_file():
            problems.append(f"{folder_prefix}: missing item file {file_rel}")
        else:
            actual_bytes = target_file.stat().st_size
            if recorded_bytes is not None and actual_bytes != recorded_bytes:
                problems.append(
                    f"{folder_prefix}: size mismatch for {file_rel} (item.json has {recorded_bytes}, file has {actual_bytes})"
                )
            if actual_bytes > limit:
                problems.append(f"{folder_prefix}: {file_rel} exceeds {f'{limit >> 20} MB' if limit >= 1 << 20 else f'{limit >> 10} KB'} limit ({actual_bytes} bytes)")
            actual_sha = hashlib.sha256(target_file.read_bytes()).hexdigest()
            if recorded_sha is not None and actual_sha != recorded_sha:
                problems.append(f"{folder_prefix}: sha256 mismatch for {file_rel}")
            if expected_kind == "preset":
                try:
                    if not preset_bundle:
                        read_preset(target_file)
                    elif read_bundle(target_file)[0] != "preset":
                        problems.append(f"{folder_prefix}: {file_rel} is a project bundle, not a preset")
                except Rejected as rejected:
                    problems.append(f"{folder_prefix}: {rejected}")
            if expected_kind == "theme":
                try:
                    read_theme(target_file)
                except Rejected as rejected:
                    problems.append(f"{folder_prefix}: {rejected}")
            if expected_kind == "brush":
                try:
                    read_brush(target_file)
                except Rejected as rejected:
                    problems.append(f"{folder_prefix}: {rejected}")
            if expected_kind == "tool":
                try:
                    manifest, files = read_tool(target_file)[:2]
                    if info.get("minVersion") != manifest["minVersion"]:
                        problems.append(f"{folder_prefix}item.json: minVersion must be {manifest['minVersion']}, the minVersion in the tool's tool.json")
                    logo_file = folder / "logo.svg"
                    if info.get("logo") != f"{folder_prefix}logo.svg" or not logo_file.is_file() or logo_file.read_bytes() != files["logo.svg"]:
                        problems.append(f"{folder_prefix}: logo must be {folder_prefix}logo.svg, the same file as logo.svg in the package")
                    try:
                        revoked = load_revoked(root) or []
                    except (OSError, ValueError):
                        revoked = []
                    if package_hash(files) in revoked:
                        problems.append(f"{folder_prefix}: this package is revoked in revoked-tools.json; remove the folder")
                except Rejected as rejected:
                    problems.append(f"{folder_prefix}: {rejected}")
            if expected_kind == "effect":
                try:
                    effects = read_effects(target_file, info.get("official") is True)[0]
                    if info.get("contents") != effect_contents(effects, effects[0].get("author"), folder_prefix):
                        problems.append(f"{folder_prefix}item.json: contents must list every effect as creator.id with its name, version, thumbnail and hero")
                    if info.get("official") is not True and len(effects) > OLD_EFFECT_PACK_LIMIT and (not is_non_bool_int(info.get("minVersion")) or info["minVersion"] < BIG_PACK_VERSION):
                        problems.append(f"{folder_prefix}item.json: a pack of more than {OLD_EFFECT_PACK_LIMIT} effects needs minVersion {BIG_PACK_VERSION} or higher")
                    effect_pictures = {picture for effect in effects for picture in effect_picture_names(effect["id"])}
                    for effect in effects:
                        for picture, hero in zip(effect_picture_names(effect["id"]), (False, True)):
                            try:
                                check_effect_picture(folder / "thumbs" / picture, hero)
                            except Rejected as rejected:
                                problems.append(f"{folder_prefix}: {rejected}")
                except Rejected as rejected:
                    problems.append(f"{folder_prefix}: {rejected}")

    thumb_rel = info.get("thumbnail")
    has_valid_thumb = False
    if expected_kind == "bundle" and thumb_rel is None:
        problems.append(f"{folder_prefix}item.json: bundles must have a thumbnail")
    if expected_kind in ("preset", "brush", "tool", "theme"):
        picture = "shows the logo" if expected_kind == "tool" else "draws the picture itself"
        if thumb_rel is not None:
            problems.append(f"{folder_prefix}item.json: {kind_dir_name} have no thumbnail; the app {picture}")
        if (folder / "thumb.webp").exists():
            problems.append(f"{folder_prefix}: {kind_dir_name} have no thumb.webp; the app {picture}")
    elif expected_kind == "effect" and thumb_rel is None and (folder / "thumb.webp").exists():
        problems.append(f"{folder_prefix}: thumb.webp is only allowed with a thumbnail field in item.json")
    elif thumb_rel is not None:
        thumb_error = validate_repo_path(thumb_rel, folder_prefix)
        if thumb_error:
            problems.append(f"{folder_prefix}item.json: invalid thumbnail path ({thumb_error})")
        elif thumb_rel != f"{folder_prefix}thumb.webp":
            problems.append(f"{folder_prefix}item.json: thumbnail must be {folder_prefix}thumb.webp")
        else:
            has_valid_thumb = True
            thumb_file = root / thumb_rel
            if not thumb_file.is_file():
                problems.append(f"{folder_prefix}: missing thumbnail {thumb_rel}")
            elif thumb_file.stat().st_size > THUMB_LIMIT:
                problems.append(f"{folder_prefix}: {thumb_rel} is larger than 4 MB")
            else:
                with thumb_file.open("rb") as thumb:
                    if not is_webp(thumb.read(12)):
                        problems.append(f"{folder_prefix}: {thumb_rel} is not a WebP picture")

    allowed_names = {"item.json"}
    if item_file_name is not None:
        allowed_names.add(item_file_name)
    if has_valid_thumb:
        allowed_names.add("thumb.webp")
    if expected_kind == "tool":
        allowed_names.add("logo.svg")
    for child in sorted(folder.iterdir()):
        if expected_kind == "effect" and child.name == "thumbs" and child.is_dir():
            for picture in sorted(child.iterdir()):
                if picture.is_dir() or picture.name not in effect_pictures:
                    problems.append(f"{folder_prefix}: stray entry thumbs/{picture.name}")
        elif expected_kind == "tool" and child.name in TOOL_SOURCE_FOLDERS and child.is_dir():
            continue
        elif child.is_dir() or child.name not in allowed_names:
            problems.append(f"{folder_prefix}: stray entry {child.name}")


def check_repo(root=ROOT):
    problems = []

    for rel_readme in REQUIRED_READMES:
        readme_path = root / rel_readme
        if not readme_path.is_file():
            problems.append(f"missing required README: {rel_readme}")
        elif not readme_path.read_text(encoding="utf-8").strip():
            problems.append(f"empty required README: {rel_readme}")

    for kind_dir_name, expected_kind in KIND_FOLDERS.items():
        kind_dir = root / kind_dir_name
        if not kind_dir.is_dir():
            problems.append(f"missing folder: {kind_dir_name}/")
            continue
        for entry in sorted(kind_dir.iterdir()):
            if not entry.is_dir():
                if entry.name != "README.md":
                    problems.append(f"stray file in {kind_dir_name}/: {entry.name}")
                continue
            check_item_folder(root, kind_dir_name, expected_kind, entry, problems)

    owners = {}
    for item, entries in effect_ids_in_repo(root).items():
        for entry in entries:
            if entry["id"] in owners and owners[entry["id"]] != item:
                problems.append(f"effect {entry['id']} is in both {owners[entry['id']]} and {item}")
            owners.setdefault(entry["id"], item)

    try:
        expected_index = render_index(root)
    except (OSError, ValueError, UnicodeDecodeError) as error:
        problems.append(f"cannot build index.json: {error}")
    else:
        index_path = root / "index.json"
        if not index_path.is_file():
            problems.append("missing index.json")
        else:
            try:
                actual_index = index_path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as error:
                problems.append(f"cannot read index.json: {error}")
            else:
                if actual_index != expected_index:
                    problems.append("index.json does not match what 'index' would write")
        packs_path = root / "packs.json"
        if not packs_path.is_file() or packs_path.read_text(encoding="utf-8") != render_packs(expected_index):
            problems.append("packs.json does not match what 'index' would write")

    return problems


def create_fake_bundle(path, community=None, padding=0, thumb=b"RIFF0000WEBP", scene='<scene title="Glow intro"/>', media=None):
    with zipfile.ZipFile(path, "w") as bundle:
        bundle.writestr("project.xml", scene)
        manifest = {
            "format": "absentmotion-package",
            "version": 1,
            "title": "Glow intro",
            "project": "project.xml",
            "media": [],
            "fonts": [],
        }
        if media is not None:
            bundle.writestr(media, b"RIFF0000WEBP")
            manifest["media"].append({"uri": f"amproj:{media}", "file": media.split("_", 1)[1], "entry": media})
        if community is not None:
            manifest["community"] = community
            if thumb is not None:
                bundle.writestr("community/thumb.webp", thumb)
        if padding:
            bundle.writestr("media/1_big.bin", b"\0" * padding, compress_type=zipfile.ZIP_STORED)
        bundle.writestr("manifest.json", json.dumps(manifest))


def create_fake_preset(path, xml_text):
    path.write_text(xml_text, encoding="utf-8")


def fake_webp(side, frames=0, ms=0):
    chunk = lambda kind, body: kind + len(body).to_bytes(4, "little") + body + b"\0" * (len(body) & 1)
    body = chunk(b"VP8X", bytes([2 if frames else 0, 0, 0, 0]) + (side - 1).to_bytes(3, "little") * 2)
    for _ in range(frames):
        body += chunk(b"ANMF", bytes(12) + (ms // frames).to_bytes(3, "little") + bytes(1))
    return b"RIFF" + (len(body) + 4).to_bytes(4, "little") + b"WEBP" + body


def fake_png(width, height):
    chunk = lambda kind, body: len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")
    rows = b"".join(b"\0" + b"\xff\xff\xff\x80" * width for _ in range(height))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", width.to_bytes(4, "big") + height.to_bytes(4, "big") + bytes([8, 6, 0, 0, 0])) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def create_fake_brush(path, details, pictures):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("brush.json", json.dumps(details))
        for name, data in pictures.items():
            archive.writestr(name, data)


def write_fake_thumbs(folder, ids):
    folder.mkdir(parents=True, exist_ok=True)
    for effect_id in ids:
        small, hero = effect_picture_names(effect_id)
        (folder / small).write_bytes(fake_webp(EFFECT_THUMB_SIDE, frames=30, ms=2000))
        (folder / hero).write_bytes(fake_webp(EFFECT_HERO_SIDE))
    return folder


def expect_rejected(action, expected_fragment):
    try:
        action()
    except Rejected as rejected:
        if expected_fragment not in str(rejected):
            raise AssertionError(f"expected {expected_fragment!r} in {str(rejected)!r}")
        return
    raise AssertionError(f"expected rejection containing {expected_fragment!r}")


def selftest():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        for rel_readme in REQUIRED_READMES:
            readme_path = root / rel_readme
            readme_path.parent.mkdir(parents=True, exist_ok=True)
            readme_path.write_text("# Test\n\nPlaceholder.\n", encoding="utf-8")
        rebuild_index(root)
        assert check_repo(root) == []

        details = {
            "title": "Glow Intro!",
            "description": "A glowing title",
            "tags": ["Text", "Glow"],
            "creator": "Someone",
            "thumbnail": "community/thumb.webp",
            "width": 1080,
            "height": 1920,
            "lengthMs": 4000,
            "thumbnailMs": 1200,
            "fps": 60,
        }
        good_bundle = root / "good.absproj"
        create_fake_bundle(good_bundle, details)
        assert add_item(good_bundle, root) == "bundles/glow-intro"
        assert add_item(good_bundle, root) == "bundles/glow-intro-2"

        bundle_item = json.loads((root / "bundles/glow-intro/item.json").read_text(encoding="utf-8"))
        assert bundle_item["kind"] == "bundle"
        assert bundle_item["file"] == "bundles/glow-intro/glow-intro.absproj"
        assert bundle_item["thumbnail"] == "bundles/glow-intro/thumb.webp"
        assert bundle_item["fps"] == 60
        assert (root / "bundles/glow-intro/thumb.webp").read_bytes() == b"RIFF0000WEBP"

        good_preset = root / "fade.xml"
        create_fake_preset(good_preset, '<scene title="Fade In"><shape id="1"/></scene>')
        assert add_item(
            good_preset,
            root,
            creator="PresetMaker",
            description="Smooth fade",
            tags="Shape, Fade",
        ) == "presets/fade-in"
        assert add_item(good_preset, root) == "presets/fade-in-2"

        preset_item = json.loads((root / "presets/fade-in/item.json").read_text(encoding="utf-8"))
        assert preset_item["kind"] == "preset"
        assert preset_item["file"] == "presets/fade-in/fade-in.xml"
        assert "thumbnail" not in preset_item
        assert preset_item["tags"] == ["Shape", "Fade"]
        assert sorted(child.name for child in (root / "presets/fade-in").iterdir()) == ["fade-in.xml", "item.json"]
        preset_two = json.loads((root / "presets/fade-in-2/item.json").read_text(encoding="utf-8"))
        assert "thumbnail" not in preset_two

        index = json.loads((root / "index.json").read_text(encoding="utf-8"))
        assert index["format"] == INDEX_FORMAT
        assert index["version"] == INDEX_VERSION
        assert sorted(entry["name"] for entry in index["items"]) == ["fade-in", "fade-in-2", "glow-intro", "glow-intro-2"]
        added_order = [(entry["added"], entry["name"]) for entry in index["items"]]
        assert added_order == sorted(added_order, reverse=True), added_order
        assert all(re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", entry["added"]) for entry in index["items"])
        assert all("path" not in entry for entry in index["items"])
        assert check_repo(root) == []

        plain_bundle = root / "plain.absproj"
        create_fake_bundle(plain_bundle)
        expect_rejected(lambda: add_item(plain_bundle, root), "not a Community bundle")

        png_thumb = root / "png-thumb.absproj"
        create_fake_bundle(png_thumb, details, thumb=b"\x89PNG\r\n\x1a\n0000")
        expect_rejected(lambda: add_item(png_thumb, root), "not a WebP picture")

        huge_thumb = root / "huge-thumb.absproj"
        create_fake_bundle(huge_thumb, details, thumb=b"RIFF0000WEBP" + b"\0" * THUMB_LIMIT)
        expect_rejected(lambda: add_item(huge_thumb, root), "larger than 4 MB")

        damaged_bundle = root / "damaged.absproj"
        create_fake_bundle(damaged_bundle, details, padding=1000)
        damaged_bytes = bytearray(damaged_bundle.read_bytes())
        damaged_bytes[damaged_bytes.index(b"\0" * 1000) + 500] = 1
        damaged_bundle.write_bytes(bytes(damaged_bytes))
        expect_rejected(lambda: add_item(damaged_bundle, root), "is damaged")

        over_bundle = root / "big.absproj"
        create_fake_bundle(over_bundle, details, padding=BUNDLE_LIMIT + 1)
        expect_rejected(lambda: add_item(over_bundle, root), "the limit is 20 MB")

        over_preset = root / "big.xml"
        create_fake_preset(
            over_preset,
            f'<scene title="Big"><shape note="{"a" * PRESET_LIMIT}"/></scene>',
        )
        expect_rejected(lambda: add_item(over_preset, root), "the limit is 1 MB")

        bad_xml = root / "broken.xml"
        create_fake_preset(bad_xml, "<scene><shape/>")
        expect_rejected(lambda: add_item(bad_xml, root), "not valid XML")

        wrong_root = root / "wrong-root.xml"
        create_fake_preset(wrong_root, '<project title="X"><shape/></project>')
        expect_rejected(lambda: add_item(wrong_root, root), "root tag must be <scene>")

        no_layer = root / "no-layer.xml"
        create_fake_preset(no_layer, '<scene title="X"><metadata/></scene>')
        expect_rejected(lambda: add_item(no_layer, root), "no layer element")

        two_layers = root / "two-layers.xml"
        create_fake_preset(two_layers, '<scene title="Two"><shape/><text/></scene>')
        expect_rejected(lambda: add_item(two_layers, root), "a preset has one")

        no_title = root / "no-title.xml"
        create_fake_preset(no_title, "<scene><text/></scene>")
        expect_rejected(lambda: add_item(no_title, root), "no title attribute")

        expect_rejected(lambda: add_item(good_bundle, root, creator="Someone"), "only apply to .xml presets")
        expect_rejected(lambda: add_item(good_preset, root, thumbs=root), "--thumbs only apply to effects")

        preset_folder = root / "presets/fade-in"
        stray_thumb = preset_folder / "thumb.webp"
        stray_thumb.write_bytes(b"RIFF0000WEBP")
        thumb_problems = check_repo(root)
        assert any("presets have no thumb.webp" in problem for problem in thumb_problems), thumb_problems
        stray_thumb.unlink()
        assert check_repo(root) == []

        preset_json = preset_folder / "item.json"
        saved_json = preset_json.read_text(encoding="utf-8")
        with_thumb = json.loads(saved_json)
        with_thumb["thumbnail"] = "presets/fade-in/thumb.webp"
        preset_json.write_text(json.dumps(with_thumb, indent=1) + "\n", encoding="utf-8")
        rebuild_index(root)
        field_problems = check_repo(root)
        assert any("presets have no thumbnail" in problem for problem in field_problems), field_problems
        preset_json.write_text(saved_json, encoding="utf-8")
        rebuild_index(root)
        assert check_repo(root) == []

        thumb_target = root / "bundles/glow-intro/thumb.webp"
        saved_thumb = thumb_target.read_bytes()
        thumb_target.write_bytes(b"\x89PNG\r\n\x1a\n0000")
        webp_problems = check_repo(root)
        assert any("not a WebP picture" in problem for problem in webp_problems), webp_problems
        thumb_target.write_bytes(saved_thumb)
        assert check_repo(root) == []

        bundle_target = root / "bundles/glow-intro/glow-intro.absproj"
        original_bytes = bundle_target.read_bytes()
        bundle_target.write_bytes(original_bytes + b"X")
        changed_problems = check_repo(root)
        assert any("size mismatch" in problem for problem in changed_problems), changed_problems
        flipped_byte = bytes([original_bytes[-1] ^ 0xFF])
        bundle_target.write_bytes(original_bytes[:-1] + flipped_byte)
        hash_problems = check_repo(root)
        assert any("sha256 mismatch" in problem for problem in hash_problems), hash_problems
        bundle_target.write_bytes(original_bytes)
        assert check_repo(root) == []

        long_preset = root / "long.xml"
        create_fake_preset(long_preset, f'<scene title="{"a" * 60}"><text/></scene>')
        first_long = add_item(long_preset, root)
        second_long = add_item(long_preset, root)
        assert len(first_long.split("/")[1]) == SLUG_LIMIT
        assert len(second_long.split("/")[1]) == SLUG_LIMIT and second_long.endswith("-2")
        assert check_repo(root) == []

        stray_file = root / "presets/fade-in/extra.txt"
        stray_file.write_text("stray", encoding="utf-8")
        stray_problems = check_repo(root)
        assert any("stray entry extra.txt" in problem for problem in stray_problems), stray_problems
        stray_file.unlink()
        assert check_repo(root) == []

        preset_json_path = root / "presets/fade-in/item.json"
        saved_preset_json = preset_json_path.read_text(encoding="utf-8")
        bad_preset_data = json.loads(saved_preset_json)
        bad_preset_data["file"] = "../fade-in.xml"
        preset_json_path.write_text(json.dumps(bad_preset_data) + "\n", encoding="utf-8")
        path_problems = check_repo(root)
        assert any("invalid file path" in problem for problem in path_problems), path_problems
        preset_json_path.write_text(saved_preset_json, encoding="utf-8")
        assert check_repo(root) == []

        preset_readme = root / "presets/README.md"
        saved_readme = preset_readme.read_text(encoding="utf-8")
        preset_readme.unlink()
        readme_problems = check_repo(root)
        assert any("presets/README.md" in problem for problem in readme_problems), readme_problems
        preset_readme.write_text(saved_readme, encoding="utf-8")
        assert check_repo(root) == []

        preset_details = {
            "kind": "preset",
            "title": "Soft Glow",
            "description": "A soft glow for pictures",
            "tags": ["Glow", "Picture"],
            "creator": "PresetMaker",
            "licence": "CC BY 4.0",
            "madeWith": "5.2.0",
        }
        layer = '<shape id="{}" fillType="media" fillImage="amproj:media/1_placeholder.webp"/>'
        one_layer = f'<scene title="Soft Glow" type="preset">{layer.format(1)}</scene>'
        placeholder = "media/1_placeholder.webp"

        preset_bundle = root / "soft-glow.absproj"
        create_fake_bundle(preset_bundle, preset_details, thumb=None, scene=one_layer, media=placeholder)
        assert add_item(preset_bundle, root) == "presets/soft-glow"
        bundle_preset = json.loads((root / "presets/soft-glow/item.json").read_text(encoding="utf-8"))
        assert sorted(bundle_preset) == ["added", "bytes", "creator", "description", "file", "kind", "name", "sha256", "tags", "title"]
        assert bundle_preset["kind"] == "preset" and bundle_preset["title"] == "Soft Glow"
        assert bundle_preset["file"] == "presets/soft-glow/soft-glow.absproj"
        assert bundle_preset["tags"] == ["Glow", "Picture"]
        assert bundle_preset["bytes"] == preset_bundle.stat().st_size
        assert bundle_preset["sha256"] == hashlib.sha256(preset_bundle.read_bytes()).hexdigest()
        assert sorted(child.name for child in (root / "presets/soft-glow").iterdir()) == ["item.json", "soft-glow.absproj"]
        index_entry = next(entry for entry in json.loads((root / "index.json").read_text(encoding="utf-8"))["items"] if entry["name"] == "soft-glow")
        assert index_entry == {key: bundle_preset[key] for key in INDEX_FIELDS if key in bundle_preset}
        assert check_repo(root) == []

        project_kind = root / "project-kind.absproj"
        create_fake_bundle(project_kind, dict(details, kind="project"))
        assert add_item(project_kind, root).startswith("bundles/glow-intro-")

        two_layer_bundle = root / "two-layer.absproj"
        two_layer_scene = f'<scene title="Soft Glow" type="preset">{layer.format(1)}{layer.format(2)}</scene>'
        create_fake_bundle(two_layer_bundle, preset_details, thumb=None, scene=two_layer_scene, media=placeholder)
        expect_rejected(lambda: add_item(two_layer_bundle, root), "a preset has one")

        over_preset_bundle = root / "big-preset.absproj"
        create_fake_bundle(over_preset_bundle, preset_details, padding=BUNDLE_LIMIT + 1, thumb=None, scene=one_layer, media=placeholder)
        expect_rejected(lambda: add_item(over_preset_bundle, root), "the limit is 20 MB")

        thumb_field = root / "thumb-field.absproj"
        create_fake_bundle(thumb_field, dict(preset_details, thumbnail="community/thumb.webp"), thumb=None, scene=one_layer, media=placeholder)
        expect_rejected(lambda: add_item(thumb_field, root), "presets take no picture")
        thumb_file = root / "thumb-file.absproj"
        create_fake_bundle(thumb_file, preset_details, scene=one_layer, media=placeholder)
        expect_rejected(lambda: add_item(thumb_file, root), "presets take no picture")

        project_scene = root / "project-scene.absproj"
        create_fake_bundle(project_scene, preset_details, thumb=None, scene=f'<scene title="Soft Glow">{layer.format(1)}</scene>')
        expect_rejected(lambda: add_item(project_scene, root), "scene type is not preset")

        unknown_kind = root / "unknown-kind.absproj"
        create_fake_bundle(unknown_kind, dict(details, kind="tool"))
        expect_rejected(lambda: add_item(unknown_kind, root), "unknown kind")

        preset_bundle_folder = root / "presets/soft-glow"
        (preset_bundle_folder / "thumb.webp").write_bytes(b"RIFF0000WEBP")
        bundle_thumb_problems = check_repo(root)
        assert any("presets have no thumb.webp" in problem for problem in bundle_thumb_problems), bundle_thumb_problems
        (preset_bundle_folder / "thumb.webp").unlink()

        preset_bundle_json = preset_bundle_folder / "item.json"
        saved_bundle_json = preset_bundle_json.read_text(encoding="utf-8")
        preset_bundle_file = preset_bundle_folder / "soft-glow.absproj"
        saved_bundle_bytes = preset_bundle_file.read_bytes()
        preset_bundle_file.write_bytes(good_bundle.read_bytes())
        swapped = dict(json.loads(saved_bundle_json), bytes=good_bundle.stat().st_size, sha256=hashlib.sha256(good_bundle.read_bytes()).hexdigest())
        preset_bundle_json.write_text(json.dumps(swapped, indent=1) + "\n", encoding="utf-8")
        rebuild_index(root)
        swapped_problems = check_repo(root)
        assert any("is a project bundle, not a preset" in problem for problem in swapped_problems), swapped_problems
        preset_bundle_file.write_bytes(saved_bundle_bytes)
        preset_bundle_json.write_text(saved_bundle_json, encoding="utf-8")
        rebuild_index(root)
        assert check_repo(root) == []

        saved_index = (root / "index.json").read_text(encoding="utf-8")
        (root / "index.json").write_text('{\n "format": "absentmotion-community",\n "version": 2,\n "items": []\n}\n', encoding="utf-8")
        stale_problems = check_repo(root)
        assert any("index.json does not match" in problem for problem in stale_problems), stale_problems
        (root / "index.json").write_text(saved_index, encoding="utf-8")
        assert check_repo(root) == []

        assert effect_contents([{"id": "later", "name": "Later", "version": 2, "minVersion": 63}], "Someone", "effects/x/")[0]["minVersion"] == 63
        assert check_effect("wheel.json", {"id": "wheel", "name": "Wheel", "category": "color", "minVersion": 67, "sksl": "uniform float3 tone; half4 main(float2 p) { return half4(1); }",
                                           "params": [{"id": "tone", "label": "Tone", "type": "wheel", "default": [120, 0.5, 0]}]})["params"][0]["type"] == "wheel"
        expect_rejected(lambda: check_effect("later.json", {"id": "later", "name": "Later", "category": "color", "params": [], "sksl": "half4 main(float2 p) { return half4(1); }", "minVersion": 0}),
                        "minVersion must be a positive integer")
        effect = {"id": "simple-duotone", "name": "Simple Duotone", "category": "color", "author": "Someone", "description": "Two colors", "version": 1,
                  "params": [{"id": "amount", "type": "float", "default": 1, "min": 0, "max": 1}], "sksl": "uniform shader image;\nhalf4 main(float2 p) { return image.eval(p); }\n"}
        effect_json = root / "duotone.json"
        effect_json.write_text(json.dumps(effect), encoding="utf-8")
        thumbs = write_fake_thumbs(root / "thumbs-in", ["simple-duotone", "one", "two"])
        expect_rejected(lambda: add_item(effect_json, root, tags="Color"), "effects need thumbnails")
        for broken, reason in ((fake_webp(256), "it must be 192x192"), (fake_webp(192, frames=91, ms=2000), "the limit is 90 frames"),
                               (fake_webp(192, frames=40, ms=3200), "and 3000 ms"), (b"\x89PNG\r\n\x1a\n0000", "not a WebP picture"),
                               (fake_webp(192) + bytes(EFFECT_THUMB_LIMIT), "the limit is 150 KB")):
            (thumbs / "simple-duotone.webp").write_bytes(broken)
            expect_rejected(lambda: add_item(effect_json, root, tags="Color", thumbs=thumbs), reason)
        (thumbs / "simple-duotone.webp").write_bytes(fake_webp(EFFECT_THUMB_SIDE))
        for broken, reason in ((fake_webp(512), "it must be 720x720"), (fake_webp(720, frames=2, ms=200), "is animated"), (b"\0\0\0\x1cftypavif" + bytes(20), "not a WebP picture")):
            (thumbs / "simple-duotone.hero.webp").write_bytes(broken)
            expect_rejected(lambda: add_item(effect_json, root, tags="Color", thumbs=thumbs), reason)
        (thumbs / "simple-duotone.hero.webp").unlink()
        expect_rejected(lambda: add_item(effect_json, root, tags="Color", thumbs=thumbs), "missing thumbnail thumbs/simple-duotone.hero.webp")
        (thumbs / "simple-duotone.hero.webp").write_bytes(fake_webp(EFFECT_HERO_SIDE))
        assert not (root / "effects/simple-duotone").exists()
        assert add_item(effect_json, root, tags="Color", thumbs=thumbs) == "effects/simple-duotone"
        effect_item = json.loads((root / "effects/simple-duotone/item.json").read_text(encoding="utf-8"))
        assert effect_item["kind"] == "effect" and effect_item["creator"] == "Someone"
        assert effect_item["contents"] == [{"id": "someone.simple-duotone", "name": "Simple Duotone", "version": 1,
                                            "thumbnail": "effects/simple-duotone/thumbs/simple-duotone.webp", "hero": "effects/simple-duotone/thumbs/simple-duotone.hero.webp"}]
        assert sorted(child.name for child in (root / "effects/simple-duotone/thumbs").iterdir()) == ["simple-duotone.hero.webp", "simple-duotone.webp"]
        assert check_repo(root) == []
        hero_file = root / "effects/simple-duotone/thumbs/simple-duotone.hero.webp"
        hero_file.unlink()
        assert any("missing thumbnail thumbs/simple-duotone.hero.webp" in problem for problem in check_repo(root))
        hero_file.write_bytes(fake_webp(EFFECT_HERO_SIDE + 1))
        assert any("it must be 720x720" in problem for problem in check_repo(root))
        hero_file.write_bytes(fake_webp(EFFECT_HERO_SIDE))
        (hero_file.parent / "extra.webp").write_bytes(fake_webp(EFFECT_THUMB_SIDE))
        assert any("stray entry thumbs/extra.webp" in problem for problem in check_repo(root))
        (hero_file.parent / "extra.webp").unlink()
        (root / "effects/simple-duotone/thumb.webp").write_bytes(fake_webp(EFFECT_THUMB_SIDE))
        assert any("thumb.webp is only allowed with a thumbnail field" in problem for problem in check_repo(root))
        (root / "effects/simple-duotone/thumb.webp").unlink()
        assert check_repo(root) == []
        duotone = json.loads((root / "effects/simple-duotone/item.json").read_text())
        cover_problems = []
        check_item_metadata(dict(duotone, cover="someone.missing"), "effect", "effects/simple-duotone/", cover_problems)
        assert any("cover must be the id" in problem for problem in cover_problems)
        cover_problems = []
        check_item_metadata(dict(duotone, cover=duotone["contents"][0]["id"]), "effect", "effects/simple-duotone/", cover_problems)
        assert cover_problems == []
        assert creator_slug("After Motion Z") == "after-motion-z" and creator_slug("") == "unknown" and creator_slug("مصمم").startswith("u")
        try:
            add_item(effect_json, root, thumbs=thumbs)
            raise AssertionError("accepted the same effect twice")
        except Rejected as rejected:
            assert "already in effects/simple-duotone" in str(rejected), rejected
        pack = root / "Glow_Pack.abmfx"
        with zipfile.ZipFile(pack, "w") as archive:
            archive.writestr("one.json", json.dumps(dict(effect, id="one", name="One")))
            archive.writestr("two.json", json.dumps(dict(effect, id="two", name="Two")))
            archive.writestr("notes.txt", "ignored")
        assert add_item(pack, root, credit="Inspired by Glow Maker", thumbs=thumbs) == "effects/glow-pack"
        assert json.loads((root / "effects/glow-pack/item.json").read_text(encoding="utf-8"))["credit"] == "Inspired by Glow Maker"
        assert check_repo(root) == []
        assert any(entry["kind"] == "effect" and entry["contents"] for entry in json.loads((root / "index.json").read_text(encoding="utf-8"))["items"])
        twin = root / "effects/glow-pack/item.json"
        saved_twin = twin.read_text(encoding="utf-8")
        twin_info = json.loads(saved_twin)
        twin_info["contents"][0]["id"] = "someone.simple-duotone"
        twin.write_text(json.dumps(twin_info, indent=1) + "\n", encoding="utf-8")
        assert any("is in both" in problem for problem in check_repo(root))
        twin.write_text(saved_twin, encoding="utf-8")
        assert check_repo(root) == []
        for bad, reason in ((dict(effect, id="Bad Id"), "id must be"), (dict(effect, sksl="x" * (EFFECT_SKSL_LIMIT + 1) + "main("), "larger than 64 KB"),
                            (dict(effect, params=[{"id": "a", "type": "slider"}]), "every setting needs"), (dict(effect, sksl="no shader"), "main function")):
            effect_json.write_text(json.dumps(bad), encoding="utf-8")
            try:
                add_item(effect_json, root, thumbs=thumbs)
                raise AssertionError(f"accepted {reason}")
            except Rejected as rejected:
                assert reason in str(rejected), rejected
        effect_json.write_text(json.dumps({k: v for k, v in effect.items() if k != "author"} | {"id": "no-author"}), encoding="utf-8")
        write_fake_thumbs(thumbs, ["no-author"])
        try:
            add_item(effect_json, root, thumbs=thumbs)
            raise AssertionError("accepted an effect without an author")
        except Rejected as rejected:
            assert "need an author" in str(rejected), rejected
        big = root / "big.abmfx"
        with zipfile.ZipFile(big, "w") as archive:
            for number in range(EFFECT_PACK_LIMIT + 1):
                archive.writestr(f"e{number}.json", json.dumps(dict(effect, id=f"e{number}")))
        try:
            add_item(big, root, title="Big", thumbs=thumbs)
            raise AssertionError("accepted a pack with too many effects")
        except Rejected as rejected:
            assert "the limit is" in str(rejected), rejected
        assert check_repo(root) == []
        wide = root / "wide.abmfx"
        wide_ids = [f"w{number}" for number in range(OLD_EFFECT_PACK_LIMIT + 1)]
        with zipfile.ZipFile(wide, "w") as archive:
            for effect_id in wide_ids:
                archive.writestr(f"{effect_id}.json", json.dumps(dict(effect, id=effect_id)))
        write_fake_thumbs(thumbs, wide_ids)
        assert add_item(wide, root, title="Wide", thumbs=thumbs) == "effects/wide"
        wide_info = json.loads((root / "effects/wide/item.json").read_text(encoding="utf-8"))
        assert wide_info["minVersion"] == BIG_PACK_VERSION, wide_info.get("minVersion")
        assert check_repo(root) == []
        (root / "effects/wide/item.json").write_text(json.dumps(dict(wide_info, minVersion=1)), encoding="utf-8")
        assert any(f"needs minVersion {BIG_PACK_VERSION}" in problem for problem in check_repo(root))
        shutil.rmtree(root / "effects/wide")
        rebuild_index(root)

        tip = fake_png(32, 24)
        good_brush = root / "dry-ink.ambrush"
        create_fake_brush(good_brush, {"format": "absentmotion-brush", "version": 1, "name": "Dry Ink", "creator": "Someone", "spacing": 0.2, "flow": 0.8}, {"tip.png": tip})
        assert add_item(good_brush, root, tags="Ink, Rough") == "brushes/dry-ink"
        brush_info = json.loads((root / "brushes/dry-ink/item.json").read_text(encoding="utf-8"))
        assert brush_info["kind"] == "brush" and brush_info["creator"] == "Someone" and brush_info["tags"] == ["Ink", "Rough"], brush_info
        assert any(item["kind"] == "brush" and item["file"] == "brushes/dry-ink/dry-ink.ambrush" for item in json.loads((root / "index.json").read_text())["items"])
        assert check_repo(root) == []
        for bad, contents, reason in (
            ("no-json.ambrush", {"tip.png": tip}, "has no brush.json"),
            ("wrong-format.ambrush", {"brush.json": json.dumps({"format": "other", "version": 1, "name": "X"})}, "format absentmotion-brush"),
            ("bad-number.ambrush", {"brush.json": json.dumps({"format": "absentmotion-brush", "version": 1, "name": "X", "spacing": 9})}, "spacing must be"),
            ("unknown.ambrush", {"brush.json": json.dumps({"format": "absentmotion-brush", "version": 1, "name": "X", "jitter": 1})}, "unknown brush setting"),
            ("stray.ambrush", {"brush.json": json.dumps({"format": "absentmotion-brush", "version": 1, "name": "X"}), "run.sh": "echo"}, "may only hold"),
            ("not-png.ambrush", {"brush.json": json.dumps({"format": "absentmotion-brush", "version": 1, "name": "X"}), "tip.png": b"GIF89a"}, "not a PNG"),
            ("huge-tip.ambrush", {"brush.json": json.dumps({"format": "absentmotion-brush", "version": 1, "name": "X"}), "tip.png": fake_png(2048, 4)}, "at most 1024"),
        ):
            path = root / bad
            with zipfile.ZipFile(path, "w") as archive:
                for entry, data in contents.items():
                    archive.writestr(entry, data)
            expect_rejected(lambda: add_item(path, root), reason)
        (root / "brushes/dry-ink/thumb.webp").write_bytes(fake_webp(EFFECT_THUMB_SIDE))
        assert any("brushes have no thumb.webp" in problem for problem in check_repo(root))
        (root / "brushes/dry-ink/thumb.webp").unlink()

        good_theme = root / "night.json"
        good_theme.write_text(json.dumps({"name": "Night", "TopBar": "#000000", "Accent": "#FFFF8F66", "phone": {"HomeBg": "#000000"}}), encoding="utf-8")
        assert add_item(good_theme, root, creator="Someone") == "themes/night"
        theme_info = json.loads((root / "themes/night/item.json").read_text(encoding="utf-8"))
        assert theme_info["kind"] == "theme" and theme_info["title"] == "Night" and theme_info["file"] == "themes/night/night.json", theme_info
        assert any(item["kind"] == "theme" and item["file"] == "themes/night/night.json" for item in json.loads((root / "index.json").read_text())["items"])
        for bad_name, bad_data, expected in (
            ("bad-colour.json", {"TopBar": "black"}, "must be a colour"),
            ("unknown-key.json", {"TopBar": "#000000", "Glow": "#FFFFFF"}, "unknown theme colour"),
            ("no-colours.json", {"name": "Empty"}, "at least one colour"),
        ):
            bad_theme = root / bad_name
            bad_theme.write_text(json.dumps(bad_data), encoding="utf-8")
            try:
                read_theme(bad_theme)
                raise AssertionError(f"{bad_name} was accepted")
            except Rejected as rejected:
                assert expected in str(rejected), (bad_name, str(rejected))
        untitled = root / "untitled.json"
        untitled.write_text(json.dumps({"TopBar": "#101010"}), encoding="utf-8")
        try:
            add_item(untitled, root)
            raise AssertionError("an untitled theme was accepted without --title")
        except Rejected as rejected:
            assert "--title" in str(rejected), str(rejected)
        assert check_repo(root) == []

        signed = ROOT / "tools/text-physics/text-physics.amtool"
        with zipfile.ZipFile(signed) as archive:
            parts = {name: archive.read(name) for name in archive.namelist()}
        manifest = json.loads(parts["tool.json"])
        package = root / "incoming.amtool"
        shutil.copyfile(signed, package)
        (root / "tools/text-physics/src").mkdir(parents=True)
        (root / "tools/text-physics/src/main.js").write_bytes(parts["main.js"])
        (root / "tools/text-physics/wasm").mkdir()
        (root / "tools/text-physics/wasm/physics.c").write_text("int x;\n", encoding="utf-8")
        assert add_item(package, root, tags="Text, Physics") == "tools/text-physics"
        tool_info = json.loads((root / "tools/text-physics/item.json").read_text(encoding="utf-8"))
        assert tool_info == {"kind": "tool", "name": "text-physics", "title": manifest["name"], "creator": manifest["creator"], "description": manifest["description"],
                             "tags": ["Text", "Physics"], "added": tool_info["added"], "file": "tools/text-physics/text-physics.amtool", "bytes": signed.stat().st_size,
                             "sha256": hashlib.sha256(signed.read_bytes()).hexdigest(), "minVersion": manifest["minVersion"], "logo": "tools/text-physics/logo.svg"}, tool_info
        assert (root / "tools/text-physics/logo.svg").read_bytes() == parts["logo.svg"]
        assert (root / "tools/text-physics/text-physics.amtool").read_bytes() == signed.read_bytes()
        index = json.loads((root / "index.json").read_text(encoding="utf-8"))
        assert next(entry for entry in index["items"] if entry["kind"] == "tool") == tool_info and "revokedTools" not in index
        assert check_repo(root) == []
        expect_rejected(lambda: add_item(package, root), "already has a tool")
        expect_rejected(lambda: add_item(package, root, thumbs=root), "do not apply to tools")

        def fake_tool(name, changes):
            path = root / name
            with zipfile.ZipFile(path, "w") as archive:
                for entry, data in {**parts, **changes}.items():
                    if data is not None:
                        archive.writestr(entry, data)
            return path

        for name, changes, reason in (
            ("unsigned.amtool", {"signature.json": None}, "is not signed by AbsentMotion"),
            ("other-key.amtool", {"signature.json": json.dumps({"key": "other", "signature": "AAAA"})}, f"signature.json with key {TOOL_KEY}"),
            ("extra.amtool", {"run.sh": "echo"}, "may only hold"),
            ("nested.amtool", {"lib/util.js": "x"}, "may only hold"),
            ("no-main.amtool", {"main.js": None}, "has no main.js"),
            ("api-1.amtool", {"tool.json": json.dumps(dict(manifest, api=1))}, "with api 2"),
            ("no-description.amtool", {"tool.json": json.dumps({key: value for key, value in manifest.items() if key != "description"})}, "description in tool.json"),
            ("no-min.amtool", {"tool.json": json.dumps(dict(manifest, minVersion="68"))}, "minVersion in tool.json"),
            ("bad-id.amtool", {"tool.json": json.dumps(dict(manifest, id="Text Physics"))}, "id in tool.json"),
            ("many-wasm.amtool", {f"m{number}.wasm": b"\0asm" for number in range(5)}, "at most 4 .wasm files"),
            ("big-wasm.amtool", {"physics.wasm": bytes(TOOL_WASM_LIMIT + 1)}, "at most 4 .wasm files of at most 1 MB"),
            ("twice.amtool", {"readme.md": "x"}, "the same name twice"),
        ):
            expect_rejected(lambda: add_item(fake_tool(name, changes), root, tags="Text"), reason)
        tampered = fake_tool("tampered.amtool", {"main.js": parts["main.js"] + b"\n"})
        if java_path():
            expect_rejected(lambda: add_item(tampered, root), "is not signed by AbsentMotion")
        assert sorted(child.name for child in (root / "tools").iterdir()) == ["README.md", "text-physics"]

        tool_folder = root / "tools/text-physics"
        (tool_folder / "logo.svg").write_text("<svg/>", encoding="utf-8")
        assert any("logo must be tools/text-physics/logo.svg" in problem for problem in check_repo(root))
        (tool_folder / "logo.svg").write_bytes(parts["logo.svg"])
        (tool_folder / "notes.txt").write_text("x", encoding="utf-8")
        assert any("stray entry notes.txt" in problem for problem in check_repo(root))
        (tool_folder / "notes.txt").unlink()
        tool_json = tool_folder / "item.json"
        saved_tool_json = tool_json.read_text(encoding="utf-8")
        for changed, reason in ((dict(tool_info, minVersion=1), f"minVersion must be {manifest['minVersion']}"), (dict(tool_info, logo=None), "logo must be"),
                                (dict(tool_info, thumbnail="tools/text-physics/thumb.webp"), "tools have no thumbnail; the app shows the logo"),
                                (dict(tool_info, file="tools/text-physics/other.amtool"), "tool file must be tools/text-physics/text-physics.amtool")):
            tool_json.write_text(json.dumps({key: value for key, value in changed.items() if value is not None}, indent=1) + "\n", encoding="utf-8")
            assert any(reason in problem for problem in check_repo(root)), (reason, check_repo(root))
        logo_problems = []
        check_item_metadata(dict(duotone, logo="effects/simple-duotone/logo.svg"), "effect", "effects/simple-duotone/", logo_problems)
        assert any("logo is only allowed for tools" in problem for problem in logo_problems)
        if java_path():
            tool_file = tool_folder / "text-physics.amtool"
            tool_file.write_bytes(tampered.read_bytes())
            tool_json.write_text(json.dumps(dict(tool_info, bytes=tampered.stat().st_size, sha256=hashlib.sha256(tampered.read_bytes()).hexdigest()), indent=1) + "\n", encoding="utf-8")
            rebuild_index(root)
            assert any("is not signed by AbsentMotion" in problem for problem in check_repo(root))
            tool_file.write_bytes(signed.read_bytes())
        tool_json.write_text(saved_tool_json, encoding="utf-8")
        rebuild_index(root)
        assert check_repo(root) == []

        assert package_hash({"main.js": b"", "signature.json": b"{}", "a.wasm": b"x"}) == "e1d02677c4ce43020c573bd9fa97e6547e0f16d08ff776a10515c6262413e287"
        revoked_hash = revoke_tool(str(package), root)
        assert revoked_hash == package_hash(parts) and SHA256_PATTERN.fullmatch(revoked_hash)
        assert json.loads((root / "revoked-tools.json").read_text(encoding="utf-8")) == [revoked_hash]
        index = json.loads((root / "index.json").read_text(encoding="utf-8"))
        assert index["revokedTools"] == [revoked_hash] and index["format"] == INDEX_FORMAT and index["version"] == INDEX_VERSION
        assert any("this package is revoked" in problem for problem in check_repo(root))
        other_hash = "AB" * 32
        assert revoke_tool(other_hash, root) == other_hash.lower()
        assert revoke_tool(other_hash.lower(), root) == other_hash.lower()
        assert load_revoked(root) == [revoked_hash, other_hash.lower()]
        expect_rejected(lambda: revoke_tool("not-a-hash", root), "expected a .amtool package or its package hash")
        (root / "revoked-tools.json").write_text(json.dumps([other_hash.lower(), "XYZ"]) + "\n", encoding="utf-8")
        assert any("revoked-tools.json must be a list" in problem for problem in check_repo(root))
        (root / "revoked-tools.json").write_text(json.dumps([other_hash.lower()], indent=1) + "\n", encoding="utf-8")
        rebuild_index(root)
        assert json.loads((root / "index.json").read_text(encoding="utf-8"))["revokedTools"] == [other_hash.lower()]
        assert check_repo(root) == []

    print("selftest passed")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="community.py",
        description="Manage AbsentMotion Community bundles, presets, effects, brushes, tools, and index.json.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="add .absproj project or preset bundles, .xml presets, .abmfx and .json effects, .ambrush brushes, or signed .amtool tools")
    add_parser.add_argument("files", nargs="+", type=Path, metavar="FILE", help="project or preset bundle (.absproj), preset (.xml), effect (.abmfx pack or .json), brush (.ambrush) or tool (.amtool) files to add")
    add_parser.add_argument("--creator", help="creator name for .xml presets, effects, brushes and tools (at most 80 characters; effects, brushes and tools default to their own)")
    add_parser.add_argument("--description", help="description for .xml presets, effects, brushes and tools (at most 500 characters; tools default to their own)")
    add_parser.add_argument("--tags", help="comma-separated tags for .xml presets, effects, brushes and tools (up to 8 tags, 30 characters each)")
    add_parser.add_argument("--title", help="title for an effect pack, a brush or a tool (a single effect, a brush and a tool use their own name)")
    add_parser.add_argument("--credit", help="credit line for an effect pack, for example 'Inspired by After Motion Z' (at most 120 characters)")
    add_parser.add_argument("--official", action="store_true", help="an effect pack from the AbsentMotion team (up to 500 effects and 8 MB), shown at the top of More Effects in AbsentMotion 5.4 and later")
    add_parser.add_argument("--thumbs", type=Path, help="folder with every effect's thumbnails: <id>.webp (192x192) and <id>.hero.webp (720x720)")
    add_parser.add_argument("--cover", help="for a pack: the id of the effect whose thumbnail stands for the pack (default: the effect with the most detailed thumbnail)")
    add_parser.add_argument("--thumbnail", type=Path, help="for a pack: its own WebP picture (at most 4 MB), shown instead of an effect's thumbnail")

    revoke_parser = subparsers.add_parser("revoke", help="turn a tool off in every app: add its package hash to revoked-tools.json")
    revoke_parser.add_argument("target", metavar="PACKAGE_OR_HASH", help="the tool's .amtool package or its package hash")
    subparsers.add_parser("index", help="rebuild index.json from all item.json files")
    subparsers.add_parser("check", help="verify item files, metadata, paths, READMEs, and index.json")
    subparsers.add_parser("selftest", help="run built-in self-tests in temporary folders")
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "selftest":
        selftest()
        return 0

    if args.command == "index":
        try:
            rebuild_index(ROOT)
        except (OSError, ValueError, UnicodeDecodeError) as error:
            print(f"error: {error}", file=sys.stderr)
            return 1
        print("index.json rebuilt")
        return 0

    if args.command == "check":
        problems = check_repo(ROOT)
        if problems:
            for problem in problems:
                print(problem, file=sys.stderr)
            return 1
        print("check passed")
        return 0

    if args.command == "revoke":
        try:
            print(f"revoked {revoke_tool(args.target, ROOT)}")
        except Rejected as rejected:
            print(f"rejected: {rejected}", file=sys.stderr)
            return 1
        except (OSError, ValueError, UnicodeDecodeError) as error:
            print(f"error: {error}", file=sys.stderr)
            return 1
        return 0

    if args.command == "add":
        failed = 0
        for file in args.files:
            try:
                added_folder = add_item(
                    file,
                    root=ROOT,
                    creator=args.creator,
                    description=args.description,
                    tags=args.tags,
                    title=args.title,
                    credit=args.credit,
                    thumbs=args.thumbs,
                    official=args.official,
                    cover=args.cover,
                    thumbnail=args.thumbnail,
                )
                print(f"added {added_folder}")
            except Rejected as rejected:
                print(f"rejected: {rejected}", file=sys.stderr)
                failed += 1
            except (OSError, ValueError, UnicodeDecodeError) as error:
                print(f"error: {file.name}: {error}", file=sys.stderr)
                failed += 1
        return 1 if failed else 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
