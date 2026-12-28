"""Write self-contained HTML and a labeled PNG from membrane headgroup coordinates."""

import json
import os
from pathlib import Path
import subprocess
import sys


def dependency_path():
    python_tag = f"python{sys.version_info.major}.{sys.version_info.minor}"
    return Path.home() / ".local" / "state" / "charmm-gui-codex" / "preview-deps" / python_tag


def pillow():
    private = dependency_path()
    if private.is_dir() and str(private) not in sys.path:
        sys.path.insert(0, str(private))
    from PIL import Image, ImageDraw, ImageFont
    return Image, ImageDraw, ImageFont


def setup():
    if os.name != "nt":
        try:
            pillow()
        except ImportError:
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "--only-binary=:all:",
                 "--target", str(dependency_path()), "Pillow>=10.4"],
                check=True, timeout=180,
            )
    return {"png_available": True}


def export(base, data):
    html_path = base.with_suffix(".html")
    png_path = base.with_suffix(".png")
    encoded = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    template = Path(__file__).with_name("membrane_preview.html").read_text(encoding="utf-8")
    with html_path.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(template.replace("__MEMBRANE_DATA__", encoded, 1))
    result = {"html": str(html_path), "png": None}
    try:
        draw_png(png_path, data)
    except (ImportError, OSError) as error:
        result["png_error"] = (
            "Run setup-preview in the plugin terminal to enable PNG export."
            if isinstance(error, ImportError) else str(error)
        )
    else:
        result["png"] = str(png_path)
    return result


def draw_png(path, data):
    ink, muted, edge = "#182831", "#52636C", "#AEC0C9"
    commands = []

    def text_at(xy, text, font, fill, anchor="lt", bold=False, max_width=None):
        commands.append({"kind": "text", "xy": xy, "text": text, "size": font,
                         "fill": fill, "anchor": anchor, "bold": bold, "max_width": max_width})

    class Shapes:
        def rectangle(self, bounds, outline, width=1, fill=None):
            commands.append({"kind": "rectangle", "bounds": bounds, "outline": outline,
                             "width": width, "fill": fill})

        def line(self, coords, fill, width):
            commands.append({"kind": "line", "bounds": coords, "fill": fill, "width": width})

        def ellipse(self, bounds, fill, outline, width):
            commands.append({"kind": "ellipse", "bounds": bounds, "fill": fill,
                             "outline": outline, "width": width})

    draw = Shapes()

    def frame(bounds):
        draw.rectangle(bounds, fill="white", outline="#D5E1E6", width=2)

    text_at((49, 35), data["title"], fill=ink, font=48, bold=True)
    text_at((51, 101), data["details"], fill=muted, font=22)
    for index, caption in enumerate(data["labels"]):
        card = (50 + index*448, 155, 486 + index*448, 211)
        frame(card)
        x0, y0 = card[:2]
        color = data["colors"][index] if index < 2 else ink
        text_at((x0+19, y0+17), caption, fill=color, font=23, bold=True, max_width=398)

    def project(panel, name, axes, selected=None):
        x0, y0, x1, y1 = panel
        frame(panel)
        text_at((x0+25, y0+21), name, font=32, bold=True, fill=ink)
        h_index, v_index = axes
        horizontal, vertical = data["box"][h_index], data["box"][v_index]
        scale = min((x1-x0-109)/horizontal, (y1-y0-142)/vertical)
        left = (x0+x1-horizontal*scale)/2+8
        top = y0 + 81 + ((y1-y0-142) - vertical*scale)/2
        right, bottom = left+horizontal*scale, top+vertical*scale
        draw.rectangle((left,top,right,bottom), outline=edge, width=2)
        names = ("x", "y", "z")
        text_at(((left+right)/2,bottom+32), f"{names[h_index]} (nm)", font=19, fill=muted, anchor="mt")
        text_at((left,top-24), f"{names[v_index]} (nm)", font=19, fill=muted, anchor="lt")
        for value, px in ((0,left),(horizontal,right)):
            text_at((px,bottom+7), f"{value:.2f}", font=19, fill=muted, anchor="mt")
        for value, py in ((0,bottom),(vertical,top)):
            text_at((left-8,py), f"{value:.2f}", font=19, fill=muted, anchor="rm")
        if data["schematic"] and selected is None:
            for index, height in enumerate((vertical, 0)):
                y = bottom-height*scale
                draw.line((left,y,right,y), fill=data["colors"][index], width=4)
        if data["schematic"] and selected is not None:
            draw.rectangle((left,top,right,bottom), outline=data["colors"][selected], width=4)
        radius = 4 if data["schematic"] else 7
        for point in data["points"]:
            leaflet = point[0]
            if selected is not None and selected != leaflet:
                continue
            x = left+point[h_index+1]*scale
            y = bottom-point[v_index+1]*scale
            draw.ellipse((x-radius,y-radius,x+radius,y+radius),
                         fill=data["colors"][leaflet], outline="white", width=1)

    project((50,237,678,765), "Side", (0,2))
    project((694,237,1035,765), "Upper · top", (0,1), 0)
    project((1051,237,1390,765), "Lower · top", (0,1), 1)
    text_at((51, 803), data["note"], fill=muted, font=22)

    if os.name == "nt":
        draw_windows(path, commands)
    else:
        draw_pillow(path, commands)


def draw_windows(path, commands):
    powershell = (Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" /
                  "WindowsPowerShell" / "v1.0" / "powershell.exe")
    script = Path(__file__).with_name("draw_preview.ps1").read_text(encoding="utf-8")
    try:
        result = subprocess.run(
            [str(powershell), "-NoProfile", "-NonInteractive", "-Command", script],
            input=json.dumps(commands).encode("ascii"), capture_output=True, check=True, timeout=40,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise OSError("Windows could not create the PNG. The HTML preview is available.") from error
    if not result.stdout.startswith(b"\x89PNG\r\n\x1a\n"):
        raise OSError("Windows returned an invalid PNG.")
    with path.open("xb") as handle:
        handle.write(result.stdout)


def draw_pillow(path, commands):
    Image, ImageDraw, ImageFont = pillow()
    image = Image.new("RGB", (1440, 860), "#EFF4F6")
    draw = ImageDraw.Draw(image)
    fonts = {}
    for command in commands:
        kind = command["kind"]
        if kind != "text":
            options = {key: command[key] for key in ("fill", "outline", "width") if key in command}
            getattr(draw, kind)(tuple(command["bounds"]), **options)
            continue
        key = (command["size"], command["bold"])
        if key not in fonts:
            size, bold = key
            name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
            try:
                fonts[key] = ImageFont.truetype(name, size)
            except OSError:
                fonts[key] = ImageFont.load_default()
        font = fonts[key]
        text = command["text"]

        def bounds(value):
            if hasattr(draw, "textbbox"):
                return draw.textbbox((0, 0), value, font=font)
            width, height = draw.textsize(value, font=font)
            return 0, 0, width, height

        left, top, right, bottom = bounds(text)
        limit = command["max_width"]
        if limit and right-left > limit:
            shortened = text
            while shortened:
                shortened = shortened[:-1]
                text = shortened.rstrip() + "..."
                left, top, right, bottom = bounds(text)
                if right-left <= limit:
                    break
        x, y = command["xy"]
        align, valign = command["anchor"]
        if align == "m":
            x -= (right-left)/2
        elif align == "r":
            x -= right-left
        if valign == "m":
            y -= (bottom-top)/2
        draw.text((x-left, y-top), text, font=font, fill=command["fill"])
    with path.open("xb") as handle:
        image.save(handle, format="PNG", optimize=True)
