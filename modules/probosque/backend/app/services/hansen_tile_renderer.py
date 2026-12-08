"""
Self-hosted XYZ PNG tile renderer for UMD Hansen GFC v1.13 Gross Tree Cover Loss (HU-VIS-09).
Reads the clipped Estado de Mexico official uint8 lossyear raster (canopy cover >= 30%)
and renders permanent, zero-expiry 256x256 RGBA WebMercator tiles.
"""

from io import BytesIO
import math
import pathlib
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image


class HansenTileRenderer:
    def __init__(self, data_root: pathlib.Path):
        self.data_root = data_root
        self._loaded = False
        self._bounds: Optional[Tuple[float, float, float, float]] = None  # min_lon, min_lat, max_lon, max_lat
        self._pyramid: List[np.ndarray] = []  # level 0 (1x), 1 (2x), 2 (4x), 3 (8x)
        self._empty_png: Optional[bytes] = None

    def _raster_path(self) -> Optional[pathlib.Path]:
        candidates = [
            self.data_root / "hansen" / "edomex_hansen_v1_13_t30.npz",
            self.data_root.parent / "hansen" / "edomex_hansen_v1_13_t30.npz",
            pathlib.Path("/data/hansen/edomex_hansen_v1_13_t30.npz"),
        ]
        for candidate in candidates:
            if candidate.exists():
                return candidate
        return None

    def is_available(self) -> bool:
        if self._loaded and self._bounds is not None and len(self._pyramid) > 0:
            return True
        return self._raster_path() is not None

    def _ensure_loaded(self) -> bool:
        if self._loaded and self._bounds is not None and len(self._pyramid) > 0:
            return True
        path = self._raster_path()
        if path is None:
            return False

        archive = np.load(path)
        lossyear = archive["lossyear"].astype(np.uint8)
        bounds = archive["bounds"].astype(np.float64)
        self._bounds = (float(bounds[0]), float(bounds[1]), float(bounds[2]), float(bounds[3]))

        pyramid = [lossyear]
        curr = lossyear
        for _ in range(3):
            h = (curr.shape[0] // 2) * 2
            w = (curr.shape[1] // 2) * 2
            if h < 64 or w < 64:
                break
            curr = curr[:h, :w].reshape(h // 2, 2, w // 2, 2).max(axis=(1, 3))
            pyramid.append(curr)

        self._pyramid = pyramid
        self._loaded = True
        return True

    def _get_empty_png(self) -> bytes:
        if self._empty_png is None:
            buf = BytesIO()
            Image.new("RGBA", (256, 256), (0, 0, 0, 0)).save(buf, format="PNG", optimize=False)
            self._empty_png = buf.getvalue()
        return self._empty_png

    @staticmethod
    def _tile_bounds_lonlat(z: int, x: int, y: int) -> Tuple[float, float, float, float]:
        n = float(1 << z)
        min_lon = x / n * 360.0 - 180.0
        max_lon = (x + 1) / n * 360.0 - 180.0
        max_lat = math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * y / n))))
        min_lat = math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * (y + 1) / n))))
        return min_lon, min_lat, max_lon, max_lat

    def render_tile(self, year: int, z: int, x: int, y: int) -> Optional[bytes]:
        if z < 0 or z > 18:
            return self._get_empty_png()
        if not self._ensure_loaded() or self._bounds is None:
            return None

        min_lon, min_lat, max_lon, max_lat = self._bounds
        t_min_lon, t_min_lat, t_max_lon, t_max_lat = self._tile_bounds_lonlat(z, x, y)

        if t_max_lon < min_lon or t_min_lon > max_lon or t_max_lat < min_lat or t_min_lat > max_lat:
            return self._get_empty_png()

        # Choose overview level based on screen pixel footprint vs raster resolution
        base = self._pyramid[0]
        base_deg_per_px = (max_lon - min_lon) / float(base.shape[1])
        tile_deg_per_px = (t_max_lon - t_min_lon) / 256.0
        ratio = tile_deg_per_px / base_deg_per_px
        level = 0
        if ratio >= 6.0 and len(self._pyramid) > 3:
            level = 3
        elif ratio >= 3.0 and len(self._pyramid) > 2:
            level = 2
        elif ratio >= 1.5 and len(self._pyramid) > 1:
            level = 1

        grid = self._pyramid[level]
        gh, gw = grid.shape

        n = float(1 << z)
        cols = np.arange(256, dtype=np.float64) + 0.5
        rows = np.arange(256, dtype=np.float64) + 0.5

        lons = (x + cols / 256.0) / n * 360.0 - 180.0
        merc_y = math.pi * (1.0 - 2.0 * (y + rows / 256.0) / n)
        lats = np.degrees(np.arctan(np.sinh(merc_y)))

        col_idx = np.floor((lons - min_lon) / (max_lon - min_lon) * gw).astype(np.int32)
        row_idx = np.floor((max_lat - lats) / (max_lat - min_lat) * gh).astype(np.int32)

        valid_col = (col_idx >= 0) & (col_idx < gw)
        valid_row = (row_idx >= 0) & (row_idx < gh)
        if not np.any(valid_col) or not np.any(valid_row):
            return self._get_empty_png()

        c_safe = np.clip(col_idx, 0, gw - 1)
        r_safe = np.clip(row_idx, 0, gh - 1)
        sampled = grid[np.ix_(r_safe, c_safe)].copy()
        valid_mask = np.outer(valid_row, valid_col)
        sampled[~valid_mask] = 0

        max_code = min(25, max(10, year - 2000))
        rgba = np.zeros((256, 256, 4), dtype=np.uint8)

        early = (sampled >= 10) & (sampled <= min(14, max_code))
        mid = (sampled >= 15) & (sampled <= min(19, max_code))
        recent = (sampled >= 20) & (sampled <= max_code)

        if not (np.any(early) or np.any(mid) or np.any(recent)):
            return self._get_empty_png()

        rgba[early] = (245, 158, 11, 230)   # #f59e0b
        rgba[mid] = (234, 88, 12, 235)      # #ea580c
        rgba[recent] = (220, 38, 38, 240)   # #dc2626

        buf = BytesIO()
        Image.fromarray(rgba, mode="RGBA").save(buf, format="PNG", optimize=False)
        return buf.getvalue()
