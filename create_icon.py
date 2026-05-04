"""Generates icon.ico for Backup Tool — HDD with arrow design."""

from pathlib import Path
from PIL import Image, ImageDraw


def make_frame(size: int) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    bg = (15, 80, 50)
    pad = max(1, size // 22)
    radius = size // 4
    draw.rounded_rectangle([pad, pad, size - pad - 1, size - pad - 1],
                           radius=radius, fill=bg)

    # HDD body
    hx1, hy1 = size * 0.10, size * 0.28
    hx2, hy2 = size * 0.90, size * 0.72
    draw.rounded_rectangle([hx1, hy1, hx2, hy2], radius=size * 0.08, fill="white")

    # HDD platter circle (right side)
    pcx, pcy = size * 0.68, size * 0.50
    pr = size * 0.14
    draw.ellipse([pcx - pr, pcy - pr, pcx + pr, pcy + pr], fill=(200, 220, 200))
    draw.ellipse([pcx - pr * 0.45, pcy - pr * 0.45,
                  pcx + pr * 0.45, pcy + pr * 0.45], fill=bg)

    # HDD connector notches (left side)
    for ny in [size * 0.38, size * 0.50, size * 0.62]:
        draw.rounded_rectangle(
            [hx1 + size * 0.04, ny - size * 0.03,
             hx1 + size * 0.14, ny + size * 0.03],
            radius=size * 0.015, fill=(160, 190, 160))

    # Down arrow (green, overlaid bottom-right)
    ax, ay = size * 0.50, size * 0.54
    aw, ah = size * 0.22, size * 0.20
    arrow_color = (50, 210, 120)
    # shaft
    draw.rectangle([ax - aw * 0.3, ay - ah,
                    ax + aw * 0.3, ay], fill=arrow_color)
    # head
    draw.polygon([
        (ax - aw * 0.7, ay),
        (ax + aw * 0.7, ay),
        (ax, ay + ah * 0.8),
    ], fill=arrow_color)

    return img


def save_icon(output: Path) -> None:
    sizes = [16, 24, 32, 48, 64, 128, 256]
    frames = [make_frame(s) for s in sizes]
    frames[0].save(str(output), format="ICO",
                   sizes=[(s, s) for s in sizes],
                   append_images=frames[1:])
    print(f"Icone salvo: {output}")


if __name__ == "__main__":
    save_icon(Path(__file__).parent / "icon.ico")
