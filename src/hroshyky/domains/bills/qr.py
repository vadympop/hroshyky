"""Finds the QR code of a receipt in a photo.

Receipts curl, and ordinary decoders expect a flat code. When they fail, the code is straightened
first: its three corner squares and the small square near the fourth corner show how the paper
bends, so a curved grid is laid over the photo and every module is read at its own place.
"""

import io
import itertools
import time
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np
import zxingcpp
from numpy.typing import NDArray
from PIL import Image, ImageOps

from hroshyky.domains.bills.receipt import ReceiptCode

type Gray = NDArray[np.uint8]
type Floats = NDArray[np.floating[Any]]

# What fits into memory without trouble. Phone photos have 12 to 50 megapixels.
MAX_PIXELS = 60_000_000
# A larger photo is made smaller: more detail only takes more time.
MAX_SIDE = 2560
# Modules in a side of the codes that hold a receipt ID or the data of an offline receipt.
SIZES = (25, 29, 33, 37, 41)
FINDER = 7  # The side of a corner square, in modules.
# A photo with a busy background has many places that look a little like a code.
TIME_LIMIT = 8.0  # Seconds.


def find_receipt_code(photo: bytes) -> ReceiptCode | None:
    """Look for the code of a receipt in a photo. Slow, so keep it out of the event loop."""
    # Some receipts have a second QR code, with an advertisement for example.
    codes = (ReceiptCode.find(text) for text in _read_qr_codes(photo))
    return next((code for code in codes if code is not None), None)


def _read_qr_codes(photo: bytes) -> Iterator[str]:
    image = _open(photo)
    if image is None:
        return
    yield from _decode(image)
    deadline = time.monotonic() + TIME_LIMIT
    for turns in range(4):
        for modules in _flat_pictures(np.ascontiguousarray(np.rot90(image, turns))):
            yield from _decode(modules)
            if time.monotonic() > deadline:
                return


def _open(photo: bytes) -> Gray | None:
    try:
        with Image.open(io.BytesIO(photo)) as image:
            if image.width * image.height > MAX_PIXELS:
                return None
            # JPEG files are read at a lower resolution at once, if that is enough.
            image.draft("L", (MAX_SIDE, MAX_SIDE))
            upright = ImageOps.exif_transpose(image).convert("L")
    except OSError, ValueError, SyntaxError, Image.DecompressionBombError:
        return None
    upright.thumbnail((MAX_SIDE, MAX_SIDE))
    return np.asarray(upright, dtype=np.uint8)


def _decode(image: Gray) -> list[str]:
    codes = zxingcpp.read_barcodes(
        image, formats=zxingcpp.BarcodeFormats(zxingcpp.BarcodeFormat.QRCode)
    )
    return [code.text for code in codes]


@dataclass(frozen=True, slots=True)
class _Finder:
    """One of the three corner squares."""

    center: Floats
    side: float
    # Clockwise from the top left, in pixels.
    corners: Floats


def _flat_pictures(image: Gray) -> Iterator[Gray]:
    """Straightened pictures of a code that is upright, more or less, but bent."""
    # Twice the size, so that the edges of small modules are placed more exactly.
    image = cv2.resize(image, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC).astype(np.uint8)
    for block in (51, 101):
        for corners in _corner_triples(_finders(image, block)):
            for size in _likely_sizes(*corners):
                yield from _straighten(image, size, *corners)


def _finders(image: Gray, block: int) -> list[_Finder]:
    """Squares in squares in squares with the proportions of a corner square, 7 : 5 : 3."""
    ink = cv2.adaptiveThreshold(
        cv2.GaussianBlur(image, (5, 5), 0),
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        block,
        10,
    )
    outlines, tree = cv2.findContours(ink, cv2.RETR_TREE, cv2.CHAIN_APPROX_NONE)
    if tree is None:
        return []
    first_child = tree.reshape(-1, 4)[:, 2]
    found = []
    for index, outline in enumerate(outlines):
        white = first_child[index]
        core = first_child[white] if white >= 0 else -1
        if core < 0:
            continue
        areas = [cv2.contourArea(outlines[i]) for i in (index, white, core)]
        # The exact ratios are 49 : 25 and 25 : 9.
        if areas[2] < 20 or not (1.4 < areas[0] / areas[1] < 3.2 and 1.7 < areas[1] / areas[2] < 5):
            continue
        corners = cv2.approxPolyDP(outline, 0.08 * cv2.arcLength(outline, True), True)
        if len(corners) != 4:
            continue
        points = corners.reshape(4, 2).astype(float)
        sums, differences = points.sum(axis=1), points[:, 0] - points[:, 1]
        order = [sums.argmin(), differences.argmax(), sums.argmax(), differences.argmin()]
        found.append(_Finder(points.mean(axis=0), float(np.sqrt(areas[0])), points[order]))
    return found


def _corner_triples(finders: list[_Finder]) -> Iterator[tuple[_Finder, _Finder, _Finder]]:
    """Top left, top right and bottom left squares that can belong to one code."""
    for corner, right, below in itertools.permutations(finders, 3):
        sides = [finder.side for finder in (corner, right, below)]
        across, down = right.center - corner.center, below.center - corner.center
        width, height = np.hypot(*across), np.hypot(*down)
        if (
            max(sides) < 1.4 * min(sides)
            and across[0] > 0
            and down[1] > 0
            and abs(across @ down) < 0.35 * width * height
            and 0.7 < width / height < 1.4
        ):
            yield corner, right, below


def _likely_sizes(corner: _Finder, right: _Finder, below: _Finder) -> list[int]:
    module = (corner.side + right.side + below.side) / 3 / FINDER
    distance = np.hypot(*(right.center - corner.center)) + np.hypot(*(below.center - corner.center))
    guess = distance / 2 / module + FINDER
    near = [size for size in SIZES if abs(size - guess) < 4.5]
    return sorted(near, key=lambda size: abs(size - guess))


def _terms(u: Floats, v: Floats, count: int) -> Floats:
    """The surface of the paper is a polynomial of the module coordinates, for x and for y."""
    terms = (np.ones_like(u), u, v, u * v, u * u, v * v, u * u * v, u * v * v, u**3, v**3)
    return np.stack(terms[:count], axis=-1)


def _fit(modules: Floats, pixels: Floats, count: int) -> Floats:
    terms = _terms(modules[:, 0], modules[:, 1], count)
    surface: Floats = np.linalg.lstsq(terms, pixels, rcond=None)[0]
    return surface


def _sample(image: Floats, surface: Floats, u: Floats, v: Floats) -> Floats:
    places = (_terms(u, v, len(surface)) @ surface).astype(np.float32)
    shades = cv2.remap(image, places[..., 0], places[..., 1], cv2.INTER_LINEAR)
    return shades.astype(np.float32)


def _straighten(
    image: Gray, size: int, corner: _Finder, right: _Finder, below: _Finder
) -> Iterator[Gray]:
    """Flat pictures of the code, each a different guess."""
    far = size - FINDER
    square = np.array([(0, 0), (FINDER, 0), (FINDER, FINDER), (0, FINDER)], dtype=float)
    modules = np.vstack([square, square + np.array([far, 0]), square + np.array([0, far])])
    pixels = np.vstack([corner.corners, right.corners, below.corners])
    module = (corner.side + right.side + below.side) / 3 / FINDER
    smooth = cv2.GaussianBlur(image, (0, 0), module / 4).astype(np.float32)

    # The small square of 5 x 5 modules, near the corner that has no large one.
    surface = _fit(modules, pixels, 6)
    place = _find_alignment(smooth, surface, size - 6.5)
    # It counts as much as a large square, which has four corners.
    modules = np.vstack([modules, np.full((4, 2), size - 6.5)])
    pixels = np.vstack([pixels, np.repeat(place, 4, axis=0)])

    surfaces = [_fit(modules, pixels, count) for count in (8, 6)]
    for surface in surfaces:
        yield from _read_modules(smooth, surface, size)
    for surface in surfaces:
        yield from _read_modules(smooth, _refine(smooth, surface, modules, pixels, size), size)


def _read_modules(image: Floats, surface: Floats, size: int) -> Iterator[Gray]:
    centers = np.arange(size) + 0.5
    shades = _sample(image, surface, *np.meshgrid(centers, centers))
    local = cv2.blur(shades, (9, 9), borderType=cv2.BORDER_REFLECT)
    overall = np.full_like(shades, (np.percentile(shades, 10) + np.percentile(shades, 90)) / 2)
    for threshold in (local, overall):
        flat = np.where(shades < threshold, 0, 255).astype(np.uint8)
        flat = np.kron(flat, np.ones((8, 8), dtype=np.uint8))
        yield np.pad(flat, 40, constant_values=255)


def _refine(image: Floats, surface: Floats, modules: Floats, pixels: Floats, size: int) -> Floats:
    """Follow the paper between the squares, where it can bend in another way.

    Around the right places black and white differ the most. Between two modules they mix.
    """
    steps = np.arange(2.5, size - 2, 2.0)
    u, v = (axis.reshape(-1, 1, 1) for axis in np.meshgrid(steps, steps))
    # Less than a module: the next module would look just as sharp.
    shifts = np.arange(-0.6, 0.61, 0.15)
    shift_u, shift_v = (axis.reshape(1, -1, 1) for axis in np.meshgrid(shifts, shifts))
    near = np.arange(-2.0, 3.0)
    near_u, near_v = (axis.reshape(1, 1, -1) for axis in np.meshgrid(near, near))
    around_u, around_v = u + shift_u + near_u, v + shift_v + near_v
    # OpenCV takes at most two dimensions here.
    flat = (len(u), -1)

    points = np.vstack([np.hstack([u[:, 0], v[:, 0]]), *[modules] * 9])
    for _ in range(3):
        shades = _sample(image, surface, around_u.reshape(flat), around_v.reshape(flat))
        contrast = shades.reshape(around_u.shape).std(axis=2)
        contrast /= contrast.max(axis=1, keepdims=True) + 1e-6
        # Of two places that are equally good, the nearer one.
        best = (contrast - 0.06 * (shift_u**2 + shift_v**2)[..., 0]).argmax(axis=1)
        better_u = u[:, 0, 0] + shift_u[0, best, 0]
        better_v = v[:, 0, 0] + shift_v[0, best, 0]
        places = _terms(better_u, better_v, len(surface)) @ surface
        # The squares are certain, so they count more.
        surface = _fit(points, np.vstack([places, *[pixels] * 9]), 10)
    return surface


def _find_alignment(image: Floats, surface: Floats, expected: float) -> Floats:
    """Where the small square is, in pixels, looking around its expected place."""
    offsets = np.arange(-2.0, 3.0)
    du, dv = np.meshgrid(offsets, offsets)
    pattern = np.where(np.maximum(abs(du), abs(dv)) == 1, 1.0, -1.0).ravel()
    pattern -= pattern.mean()
    steps = expected + np.arange(-3.5, 3.6, 0.25)
    u, v = (axis.reshape(-1, 1) for axis in np.meshgrid(steps, steps))
    shades = _sample(image, surface, u + du.ravel(), v + dv.ravel())
    shades = shades - shades.mean(axis=1, keepdims=True)
    match = shades @ pattern / (np.linalg.norm(shades, axis=1) + 1e-6)
    best = match.argmax()
    place: Floats = _terms(u[best], v[best], len(surface)) @ surface
    return place
