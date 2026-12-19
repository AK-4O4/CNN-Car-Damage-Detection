"""Synthetic fleet vehicle image generator for live CNN verification batches."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def _base_vehicle_scene(
    *,
    width: int = 640,
    height: int = 480,
    body_color: tuple[int, int, int],
    seed: int,
    style: str = "sedan",
) -> tuple[Image.Image, dict[str, tuple[int, int, int, int]]]:
    """Render a realistic shaded vehicle scene with panel geometry and ambient noise."""
    rng = np.random.default_rng(seed)

    # Background: depot wall + concrete floor gradient
    y_grid = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    x_grid = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]

    bg = np.zeros((height, width, 3), dtype=np.float32)
    horizon = int(height * 0.62)
    # Upper wall
    bg[:horizon, :, 0] = 205 - 35 * y_grid[:horizon]
    bg[:horizon, :, 1] = 212 - 32 * y_grid[:horizon]
    bg[:horizon, :, 2] = 222 - 28 * y_grid[:horizon]
    # Concrete asphalt floor
    bg[horizon:, :, 0] = 92 - 22 * (y_grid[horizon:] - 0.62)
    bg[horizon:, :, 1] = 96 - 22 * (y_grid[horizon:] - 0.62)
    bg[horizon:, :, 2] = 102 - 20 * (y_grid[horizon:] - 0.62)

    # Subtle realistic texture noise
    bg += rng.normal(0.0, 4.5, size=bg.shape)
    img = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)

    # Ground shadow under vehicle
    draw.ellipse([75, 345, 565, 415], fill=(38, 40, 46))
    img = img.filter(ImageFilter.GaussianBlur(radius=3.0))
    draw = ImageDraw.Draw(img)

    r, g, b = body_color
    dark_body = (max(0, r - 38), max(0, g - 38), max(0, b - 38))
    light_body = (min(255, r + 35), min(255, g + 35), min(255, b + 35))

    if style == "van":
        body_box = (90, 155, 550, 355)
        draw.rounded_rectangle(body_box, radius=22, fill=body_color, outline=dark_body, width=3)
        draw.rectangle([95, 165, 540, 210], fill=light_body)
        # Windshield + side cargo panel
        windshield_box = (430, 175, 535, 248)
        draw.polygon([(435, 175), (518, 175), (540, 248), (435, 248)], fill=(45, 60, 78), outline=(25, 30, 38))
        draw.line([(245, 165), (245, 348)], fill=dark_body, width=2)
        draw.line([(395, 165), (395, 348)], fill=dark_body, width=2)
        headlight_box = (518, 272, 550, 308)
        draw.rounded_rectangle(headlight_box, radius=6, fill=(242, 245, 220), outline=(140, 145, 150), width=2)
        bumper_box = (480, 318, 555, 358)
        draw.rounded_rectangle(bumper_box, radius=8, fill=(52, 56, 62), outline=(30, 32, 36), width=2)
        front_wheel = (435, 310, 515, 390)
        rear_wheel = (130, 310, 210, 390)
    elif style == "truck":
        body_box = (75, 140, 560, 355)
        draw.rounded_rectangle([75, 140, 390, 330], radius=10, fill=(225, 230, 236), outline=(170, 178, 188), width=3)
        draw.rounded_rectangle([395, 175, 560, 350], radius=16, fill=body_color, outline=dark_body, width=3)
        windshield_box = (448, 190, 545, 255)
        draw.polygon([(450, 190), (532, 190), (550, 255), (450, 255)], fill=(42, 58, 76), outline=(24, 28, 34))
        headlight_box = (526, 278, 558, 312)
        draw.rounded_rectangle(headlight_box, radius=6, fill=(245, 240, 210), outline=(120, 125, 130), width=2)
        bumper_box = (488, 322, 565, 358)
        draw.rounded_rectangle(bumper_box, radius=6, fill=(48, 52, 58), outline=(28, 30, 34), width=2)
        front_wheel = (445, 310, 525, 390)
        rear_wheel = (125, 310, 205, 390)
    else:
        body_box = (85, 210, 555, 350)
        # Cabin roof
        draw.polygon([(175, 155), (395, 155), (475, 222), (125, 222)], fill=light_body, outline=dark_body)
        draw.rounded_rectangle(body_box, radius=24, fill=body_color, outline=dark_body, width=3)
        windshield_box = (340, 165, 458, 222)
        draw.polygon([(345, 165), (392, 165), (460, 220), (345, 220)], fill=(48, 64, 82), outline=(28, 34, 42))
        draw.polygon([(185, 165), (332, 165), (332, 220), (145, 220)], fill=(54, 70, 88), outline=(28, 34, 42))
        # Door seam & metallic highlight
        draw.line([(295, 222), (295, 345)], fill=dark_body, width=2)
        draw.line([(130, 258), (510, 258)], fill=light_body, width=2)
        headlight_box = (515, 256, 553, 288)
        draw.rounded_rectangle(headlight_box, radius=7, fill=(244, 246, 224), outline=(140, 145, 152), width=2)
        bumper_box = (490, 304, 560, 348)
        draw.rounded_rectangle(bumper_box, radius=10, fill=(46, 50, 56), outline=(24, 26, 30), width=2)
        front_wheel = (428, 305, 508, 385)
        rear_wheel = (132, 305, 212, 385)

    # Draw intact tires + alloy rims
    for wx1, wy1, wx2, wy2 in (rear_wheel, front_wheel):
        draw.ellipse([wx1, wy1, wx2, wy2], fill=(24, 26, 30), outline=(12, 14, 16), width=3)
        draw.ellipse([wx1 + 16, wy1 + 16, wx2 - 16, wy2 - 16], fill=(175, 182, 190), outline=(95, 102, 110), width=2)
        cx, cy = (wx1 + wx2) // 2, (wy1 + wy2) // 2
        for ang in range(0, 360, 60):
            rad = math.radians(ang)
            draw.line([cx, cy, int(cx + 22 * math.cos(rad)), int(cy + 22 * math.sin(rad))], fill=(90, 96, 104), width=3)
        draw.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=(55, 60, 66))

    # Subtle highlight gradient overlay on vehicle body
    arr = np.asarray(img, dtype=np.float32)
    highlight = 12.0 * np.exp(-((y_grid - 0.45) ** 2) / 0.025) * np.exp(-((x_grid - 0.52) ** 2) / 0.14)
    arr += highlight[..., None]
    arr += rng.normal(0.0, 2.2, size=arr.shape)
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")

    regions = {
        "windshield": windshield_box,
        "headlight": headlight_box,
        "bumper": bumper_box,
        "front_wheel": front_wheel,
        "rear_wheel": rear_wheel,
        "body": body_box,
    }
    return out, regions


def _add_shattered_glass(img: Image.Image, box: tuple[int, int, int, int], seed: int) -> Image.Image:
    rng = np.random.default_rng(seed)
    out = img.copy()
    draw = ImageDraw.Draw(out)
    x1, y1, x2, y2 = box
    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
    draw.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=(20, 24, 30), outline=(230, 238, 246), width=2)
    for _ in range(28):
        angle = rng.uniform(0, 2 * math.pi)
        length = rng.uniform(22, 68)
        ex = int(np.clip(cx + length * math.cos(angle), x1 - 8, x2 + 8))
        ey = int(np.clip(cy + length * math.sin(angle), y1 - 8, y2 + 8))
        mx = int((cx + ex) / 2 + rng.integers(-6, 7))
        my = int((cy + ey) / 2 + rng.integers(-6, 7))
        draw.line([(cx, cy), (mx, my), (ex, ey)], fill=(235, 242, 250), width=2)
    for rad in (16, 28, 42):
        draw.arc([cx - rad, cy - rad, cx + rad, cy + rad], 0, 360, fill=(215, 224, 235), width=1)
    return out


def _add_scratches_and_dent(img: Image.Image, box: tuple[int, int, int, int], seed: int, include_dent: bool = True) -> Image.Image:
    rng = np.random.default_rng(seed)
    out = img.copy()
    draw = ImageDraw.Draw(out)
    x1, y1, x2, y2 = box
    cx = (x1 + x2) // 2
    cy = (y1 + y2) // 2 + 12

    if include_dent:
        # Shaded metallic crease
        for r_off, shade in ((34, (35, 42, 52)), (22, (20, 25, 34)), (10, (130, 142, 156))):
            draw.ellipse([cx - r_off * 1.4, cy - r_off, cx + r_off * 1.4, cy + r_off], outline=shade, width=4)
        out = out.filter(ImageFilter.GaussianBlur(radius=1.5))
        draw = ImageDraw.Draw(out)

    # Sharp paint gouges/scratches
    for i in range(9):
        sx = int(cx - 85 + rng.integers(0, 40))
        sy = int(cy - 28 + i * 7 + rng.integers(-3, 4))
        ex = int(sx + rng.integers(90, 155))
        ey = int(sy + rng.integers(-8, 12))
        draw.line([(sx, sy), (ex, ey)], fill=(236, 240, 244), width=2)
        draw.line([(sx, sy + 2), (ex, ey + 2)], fill=(45, 48, 52), width=1)
    return out


def _add_broken_lamp_and_crack(img: Image.Image, lamp_box: tuple[int, int, int, int], bumper_box: tuple[int, int, int, int], seed: int) -> Image.Image:
    rng = np.random.default_rng(seed)
    out = img.copy()
    draw = ImageDraw.Draw(out)
    lx1, ly1, lx2, ly2 = lamp_box
    draw.rounded_rectangle([lx1, ly1, lx2, ly2], radius=5, fill=(32, 34, 38), outline=(190, 195, 200), width=2)
    draw.polygon([(lx1 + 4, ly1 + 4), (lx2 - 8, ly1 + 12), (lx1 + 12, ly2 - 6)], fill=(215, 195, 110))
    draw.line([(lx1, ly1), (lx2, ly2)], fill=(15, 15, 18), width=3)
    draw.line([(lx2, ly1), (lx1, ly2)], fill=(220, 220, 228), width=2)

    bx1, by1, bx2, by2 = bumper_box
    pts = [(bx1 + 15, by1 + 4)]
    cur_x, cur_y = bx1 + 15, by1 + 4
    for _ in range(6):
        cur_x += int(rng.integers(6, 12))
        cur_y += int(rng.integers(4, 10))
        pts.append((min(bx2 - 4, cur_x), min(by2 - 2, cur_y)))
    draw.line(pts, fill=(14, 15, 18), width=4)
    return out


def _add_flat_tire(img: Image.Image, wheel_box: tuple[int, int, int, int]) -> Image.Image:
    out = img.copy()
    draw = ImageDraw.Draw(out)
    wx1, wy1, wx2, wy2 = wheel_box
    # Cover old round tire bottom with sagging flat rubber bulge onto asphalt
    draw.rectangle([wx1 - 16, wy1 + 30, wx2 + 16, wy2 + 6], fill=(42, 45, 50))
    draw.polygon(
        [
            (wx1 - 14, wy2 - 6),
            (wx1 + 6, wy1 + 12),
            (wx2 - 6, wy1 + 12),
            (wx2 + 14, wy2 - 6),
        ],
        fill=(18, 20, 24),
        outline=(8, 10, 12),
    )
    # Tilted scraped wheel rim close to pavement
    draw.ellipse([wx1 + 14, wy1 + 24, wx2 - 14, wy2 - 4], fill=(160, 166, 174), outline=(70, 74, 80), width=3)
    return out


def generate_sample_vehicles() -> list[dict[str, Any]]:
    """Generate 6 synthetic fleet vehicle RGB images with metadata for live CNN inference."""
    samples: list[dict[str, Any]] = []

    # 1. Shattered windshield truck
    img1, reg1 = _base_vehicle_scene(body_color=(56, 98, 156), seed=101, style="truck")
    img1 = _add_shattered_glass(img1, reg1["windshield"], seed=201)
    samples.append(
        {
            "filename": "sample_trk401_windshield.png",
            "vehicle_plate": "TRK-401",
            "fleet_group": "Heavy Truck",
            "mileage_km": 142800,
            "image": img1,
        }
    )

    # 2. Dented + scratched delivery van
    img2, reg2 = _base_vehicle_scene(body_color=(218, 224, 232), seed=102, style="van")
    img2 = _add_scratches_and_dent(img2, reg2["body"], seed=202, include_dent=True)
    samples.append(
        {
            "filename": "sample_van208_sidepanel.png",
            "vehicle_plate": "VAN-208",
            "fleet_group": "Delivery Van",
            "mileage_km": 89400,
            "image": img2,
        }
    )

    # 3. Broken headlamp + cracked bumper sedan
    img3, reg3 = _base_vehicle_scene(body_color=(168, 48, 52), seed=103, style="sedan")
    img3 = _add_broken_lamp_and_crack(img3, reg3["headlight"], reg3["bumper"], seed=203)
    samples.append(
        {
            "filename": "sample_sed114_frontlamp.png",
            "vehicle_plate": "SED-114",
            "fleet_group": "Sedan",
            "mileage_km": 52150,
            "image": img3,
        }
    )

    # 4. Flat front tire SUV
    img4, reg4 = _base_vehicle_scene(body_color=(64, 72, 82), seed=104, style="sedan")
    img4 = _add_flat_tire(img4, reg4["front_wheel"])
    samples.append(
        {
            "filename": "sample_suv319_flattire.png",
            "vehicle_plate": "SUV-319",
            "fleet_group": "SUV",
            "mileage_km": 67320,
            "image": img4,
        }
    )

    # 5. Scratched cargo van
    img5, reg5 = _base_vehicle_scene(body_color=(48, 118, 96), seed=105, style="van")
    img5 = _add_scratches_and_dent(img5, reg5["body"], seed=205, include_dent=False)
    samples.append(
        {
            "filename": "sample_van512_scratches.png",
            "vehicle_plate": "VAN-512",
            "fleet_group": "Delivery Van",
            "mileage_km": 112050,
            "image": img5,
        }
    )

    # 6. Clean intact fleet truck
    img6, _ = _base_vehicle_scene(body_color=(42, 82, 134), seed=106, style="truck")
    samples.append(
        {
            "filename": "sample_trk770_clean.png",
            "vehicle_plate": "TRK-770",
            "fleet_group": "Heavy Truck",
            "mileage_km": 31400,
            "image": img6,
        }
    )

    return samples
