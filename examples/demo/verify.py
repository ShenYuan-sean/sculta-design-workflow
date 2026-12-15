"""Regression checks for this plate and the STEP dialect written by Sculta."""

import math
from pathlib import Path
import re
import struct


ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise SystemExit(f"FAIL: {message}")


def parameter(source, name):
    values = re.findall(rf"(?m)^{name}\s*=\s*(\d+(?:\.\d+)?)\s*$", source)
    require(len(values) == 1, f"expected one numeric assignment for {name}")
    value = float(values[0])
    require(math.isfinite(value) and value > 0, f"{name} must be positive")
    return value


def check_step(step, corners, rims):
    # Resolve CIRCLE -> AXIS2_PLACEMENT_3D -> CARTESIAN_POINT.
    # Only parse the entities emitted for this flat plate, without assuming IDs.
    require("SI_UNIT(.MILLI.,.METRE.)" in step, "expected millimetres")
    require(step.rstrip().endswith("END-ISO-10303-21;"), "incomplete STEP")
    require(step.count("MANIFOLD_SOLID_BREP(") == 1, "expected one solid")
    require(step.count("CYLINDRICAL_SURFACE(") == 5, "expected five hole walls")
    points = {
        key: tuple(map(float, xyz.split(",")))
        for key, xyz in re.findall(r"#(\d+)=CARTESIAN_POINT\('',\(([^)]+)\)\);", step)
    }
    vertices = [points[key] for key in re.findall(r"VERTEX_POINT\('',#(\d+)\)", step)]
    for corner in corners:
        require(any(math.dist(v, corner) < 1e-6 for v in vertices), f"missing corner {corner}")

    axes = dict(re.findall(r"#(\d+)=AXIS2_PLACEMENT_3D\('',#(\d+),", step))
    circles = [
        (*points[axes[key]], float(radius))
        for key, radius in re.findall(r"CIRCLE\('',#(\d+),([^)]+)\);", step)
    ]
    require(len(circles) == len(rims), "expected five circular edges on each face")
    for rim in rims:
        require(any(math.dist(c, rim) < 1e-6 for c in circles), f"missing (x, y, z, radius) {rim}")


def main():
    source = (ROOT / "bracket.sculta").read_text(encoding="utf-8-sig")
    names = "width height thickness pitch_x pitch_y hole_d bore_d".split()
    w, h, t, px, py, d, bore = (parameter(source, name) for name in names)
    # Distances from mounting holes to straight edges, bore and adjacent holes.
    web = min(
        (w - px - d) / 2, (h - py - d) / 2, (min(w, h) - bore) / 2,
        (math.hypot(px, py) - d - bore) / 2, px - d, py - d,
    )
    require(web >= 3, f"minimum web {web:.3f} mm is below the demo limit of 3 mm")

    signs = [(i, j) for i in (-1, 1) for j in (-1, 1)]
    corners = [(i*w/2, j*h/2, z) for i, j in signs for z in (0, t)]
    holes = [(0, 0, bore/2)] + [(i*px/2, j*py/2, d/2) for i, j in signs]
    rims = [(x, y, z, r) for x, y, r in holes for z in (0, t)]
    check_step((ROOT / "parts/bracket.step").read_text(encoding="utf-8"), corners, rims)

    png = (ROOT / "build/preview.png").read_bytes()
    require(png.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"), "bad PNG header")
    require(png.endswith(b"\x00\x00\x00\x00IEND\xaeB\x60\x82"), "incomplete PNG")
    require(struct.unpack_from(">II", png, 16) == (640, 640), "expected 640x640 preview")
    print(f"PASS: {w:g} x {h:g} x {t:g} mm, 5 holes, minimum web {web:.3f} mm, PNG 640x640")


if __name__ == "__main__":
    main()
