"""Create the page to print, with the markers used as a steering wheel."""

import argparse

from PIL import Image, ImageDraw

from quatro.control.camera.marker import create_marker_image

DPI = 300
A4 = (210, 297)  # mm


def to_pixels(millimeters: float) -> int:
    return round(millimeters / 25.4 * DPI)


def create_page() -> Image.Image:
    page = Image.new("L", [to_pixels(side) for side in A4], 255)
    draw = ImageDraw.Draw(page)
    top = 12
    for size in (130, 80):  # mm
        # The white border is needed by the detection: cut along the grey line
        border = size / 8
        full = size + 2 * border
        left = (A4[0] - full) / 2
        box = [to_pixels(v) for v in (left, top, left + full, top + full)]
        draw.rectangle(box, outline=170, width=3)
        marker = Image.fromarray(create_marker_image(to_pixels(size)))
        page.paste(marker, (to_pixels(left + border), to_pixels(top + border)))
        top += full + 5
    return page


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", default="marker.pdf")
    args = parser.parse_args()
    create_page().save(args.output, resolution=DPI)
