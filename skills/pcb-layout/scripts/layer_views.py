"""Composite registered PCB exports without guessing nets or altering the input files."""
import argparse
import hashlib
import json
import math
from pathlib import Path

from PIL import Image, ImageChops

COLORS = {
    "outline": "#eeeeee", "top": "#d2d7df", "bottom": "#74a5fa",
    "active": "#ffb73e", "reference": "#319887", "zones": None,
}


def unique_dict(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate manifest field")
    return data


def valid_name(value):
    return isinstance(value, str) and bool(value.strip())


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024*1024), b""):
            value.update(block)
    return value.hexdigest()


def anchors(data, key):
    pts = data["anchors"]
    if not isinstance(pts, list) or len(pts) != 3 or any(
            not isinstance(pt, list) or len(pt) != 2 or not all(finite(t) for t in pt) for pt in pts):
        raise ValueError(f"{key}: need three corresponding XY pixel anchors")
    (x, y), (u, v), (a, b) = pts
    if abs((u-x)*(b-y)-(v-y)*(a-x)) < 1:
        raise ValueError(f"{key}: collinear anchors")
    return pts


def image_pairs(spec, field, keys):
    pairs = spec.get(field, [])
    if not isinstance(pairs, list):
        raise ValueError(f"{field}: expected a list")
    for pair in pairs:
        if (not isinstance(pair, list) or len(pair) != 2 or pair[0] == pair[1]
                or not all(valid_name(name) and name in keys for name in pair)):
            raise ValueError(f"{field}: invalid signal/reference pair")
        yield pair


def alpha_support(path):
    with Image.open(path, formats=["PNG"]) as im:
        return im.convert("RGBA").getchannel("A").point(lambda p: 255 if p else 0)


def generate(manifest, out):
    spec = json.loads(manifest.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_dict)
    if spec.get("view") != "top" or not valid_name(spec.get("revision")):
        raise ValueError("Need a revision and common top view")
    for flag in ("single_sided_assembly", "copper_only"):
        if flag in spec and not isinstance(spec[flag], bool):
            raise ValueError(f"{flag}: expected boolean")
    scale = spec.get("px_per_mm")
    if "px_per_mm" in spec and (not finite(scale) or scale <= 0):
        raise ValueError("Invalid image scale")
    layers, images = spec["layers"], spec["images"]
    if (not isinstance(layers, list) or not layers or not all(map(valid_name, layers))
            or len(set(layers)) != len(layers)):
        raise ValueError("Supply distinct physical copper layers in order")
    reserved = {"top", "bottom", "outline", "zones"}
    if not isinstance(images, dict) or reserved.intersection(layers) or "outline" not in images:
        raise ValueError("Check layer names and outline image")
    sides = {"top", "bottom"}.intersection(images)
    if len(sides) != (1 if spec.get("single_sided_assembly") else 2):
        raise ValueError("Component outlines must match declared assembly sides")
    if not set(layers).issubset(images):
        raise ValueError("Missing copper image")
    masks = set(images) - reserved - set(layers)
    pairs = list(image_pairs(spec, "pairs", layers))
    net_pairs = list(image_pairs(spec, "net_pairs", masks))
    if masks != {key for pair in net_pairs for key in pair}:
        raise ValueError("Unlisted image or unused net mask")
    sources, inventory, size = {}, {}, None
    base = anchors(images["outline"], "outline")
    for key, data in images.items():
        if not valid_name(key) or not isinstance(data, dict) or not valid_name(data["file"]):
            raise ValueError("Invalid image entry")
        if data["revision"] != spec["revision"] or data["view"] != "top":
            raise ValueError(f"{key}: revision or view mismatch")
        if key in masks:
            if data["layer"] not in layers or not valid_name(data["net"]):
                raise ValueError(f"{key}: declare valid mask layer and net")
        elif "layer" in data or "net" in data:
            raise ValueError(f"{key}: layer/net tags belong on separate net masks")
        pts = anchors(data, key)
        if any(math.dist(i, j) > 1 for i, j in zip(base, pts)):
            raise ValueError(f"{key}: registration mismatch")
        path = (manifest.parent / data["file"]).resolve()
        if not path.is_relative_to(manifest.parent.resolve()):
            raise ValueError("Images must be inside the manifest directory")
        if path in sources.values():
            raise ValueError(f"{key}: duplicate input path")
        sha = digest(path)
        if "sha256" in data and sha != str(data["sha256"]).lower():
            raise ValueError(f"{key}: image checksum mismatch")
        with Image.open(path, formats=["PNG"]) as im:
            if im.width * im.height > 20000000 or (size and size != im.size) or im.is_animated:
                raise ValueError(f"{key}: expected registered still images, <= 20 MP each")
            size = im.size
            if any(not (0 <= i < im.width and 0 <= j < im.height) for i, j in pts):
                raise ValueError(f"{key}: anchor outside image")
            lo, hi = im.convert("RGBA").getchannel("A").getextrema()
            if lo != 0 or hi == 0:
                raise ValueError(f"{key}: need nonempty transparent background export")
        sources[key] = path
        inventory[key] = dict(file=data["file"], anchors=pts, sha256=sha)
        if key in masks:
            inventory[key].update(layer=data["layer"], net=data["net"])
    for key in masks:
        # A subset can still belong to a different net. The index records only user-supplied labels.
        plane = images[key]["layer"]
        outside = ImageChops.subtract(alpha_support(sources[key]), alpha_support(sources[plane]))
        if outside.getbbox():
            raise ValueError(f"{key}: nontransparent mask pixels outside {plane}")
    for a, b in net_pairs:
        if images[a]["layer"] == images[b]["layer"]:
            raise ValueError("Use distinct physical layers for signal and reference masks")

    jobs = [("placement", None, None, "placement")]
    if "zones" in sources:
        jobs.append(("planning", None, None, "planning"))
    for n, layer in enumerate(layers, 1):
        jobs.append((f"layer-{n:02}", layer, None, "layer"))
        if spec.get("copper_only"):
            jobs.append((f"copper-{n:02}", layer, None, "copper"))
    for n, (active, ref) in enumerate(pairs, 1):
        jobs.append((f"pair-{n:02}", active, ref, "layer_pair"))
    for n, (active, ref) in enumerate(net_pairs, 1):
        jobs.append((f"net-{n:02}", active, ref, "declared_net_pair"))

    def add(canvas, key, role, opacity):
        with Image.open(sources[key], formats=["PNG"]) as im:
            pic = im.convert("RGBA")
        alpha = pic.getchannel("A").point(lambda p: int(p * opacity))
        if COLORS[role]:
            pic = Image.new("RGBA", size, COLORS[role])
        pic.putalpha(alpha)
        canvas.alpha_composite(pic)

    out.mkdir(parents=True, exist_ok=False)
    index = []
    for name, active, ref, mode in jobs:
        canvas = Image.new("RGBA", size, "#121925")
        if ref:
            add(canvas, ref, "reference", 0.62)
        if active:
            add(canvas, active, "active", 0.65 if ref else 1)
        if mode == "planning":
            add(canvas, "zones", "zones", 0.65)
        if mode not in ("copper", "declared_net_pair"):
            if "bottom" in sources:
                add(canvas, "bottom", "bottom", 0.64)
            if "top" in sources:
                add(canvas, "top", "top", 0.62)
            add(canvas, "outline", "outline", 0.9)
        canvas.convert("RGB").save(out / (name + ".png"))
        entry = dict(file=name+".png", mode=mode, active=active, reference=ref, zones=mode=="planning")
        if mode == "declared_net_pair":
            entry.update(signal_layer=images[active]["layer"], reference_layer=images[ref]["layer"],
                         signal_net=images[active]["net"], reference_net=images[ref]["net"])
        index.append(entry)
    for key, path in sources.items():
        if digest(path) != inventory[key]["sha256"]:
            raise ValueError(f"{key}: input changed while generating views")
    report = dict(revision=spec["revision"], view="top", layers=layers, size_px=size,
                  declared_px_per_mm=scale, sources=inventory, colors=COLORS, views=index,
                  scope="Declared anchors, scale and net labels only. Layer pairs show ALL copper. "
                        "Registration, net identity, reference integrity and connectivity require independent checks.")
    (out / "index.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        generate(args.manifest, args.output)
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError,
            OverflowError, RecursionError, Image.DecompressionBombError) as exc:
        parser.error(str(exc))
