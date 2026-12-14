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
    def __init__(
        self,
        data_root: pathlib.Path,
        filename: str = "edomex_hansen_v1_13_t30.npz",
        epoch_colors: Optional[Dict[str, Tuple[int, int, int, int]]] = None,
    ):
        self.data_root = data_root
        self.filename = filename
        self.epoch_colors = epoch_colors or {
            "early": (245, 158, 11, 230),   # #f59e0b
            "mid": (234, 88, 12, 235),      # #ea580c
            "recent": (220, 38, 38, 240),   # #dc2626
        }
        self._loaded = False
        self._bounds: Optional[Tuple[float, float, float, float]] = None  # min_lon, min_lat, max_lon, max_lat
        self._pyramid: List[np.ndarray] = []  # level 0 (1x), 1 (2x), 2 (4x), 3 (8x)
        self._nz_r: Optional[np.ndarray] = None
        self._nz_c: Optional[np.ndarray] = None
        self._nz_code: Optional[np.ndarray] = None
        self._empty_png: Optional[bytes] = None

    def _raster_path(self) -> Optional[pathlib.Path]:
        candidates = [
            self.data_root / "hansen" / self.filename,
            self.data_root.parent / "hansen" / self.filename,
            pathlib.Path("/data/hansen") / self.filename,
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
        nz_r, nz_c = np.nonzero((lossyear >= 10) & (lossyear <= 25))
        self._nz_r = nz_r.astype(np.int32)
        self._nz_c = nz_c.astype(np.int32)
        self._nz_code = lossyear[nz_r, nz_c].astype(np.uint8)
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

        rgba[early] = self.epoch_colors["early"]
        rgba[mid] = self.epoch_colors["mid"]
        rgba[recent] = self.epoch_colors["recent"]

        buf = BytesIO()
        Image.fromarray(rgba, mode="RGBA").save(buf, format="PNG", optimize=False)
        return buf.getvalue()

    def render_bbox_overlay(
        self,
        year_from: int,
        year_to: int,
        min_lon: float,
        min_lat: float,
        max_lon: float,
        max_lat: float,
        width: int = 960,
        height: int = 780,
    ) -> Optional[bytes]:
        """
        Renders an exact equirectangular RGBA PNG overlay clipped to the requested lon/lat bbox
        showing every 30m fire-loss pixel in [year_from, year_to] without dropping sparse scars.
        """
        if not self._ensure_loaded() or self._bounds is None or self._nz_r is None or self._nz_c is None or self._nz_code is None:
            return None
        if max_lon <= min_lon or max_lat <= min_lat or width <= 0 or height <= 0:
            return self._get_empty_png()

        r_min_lon, r_min_lat, r_max_lon, r_max_lat = self._bounds
        base_h, base_w = self._pyramid[0].shape
        deg_x = (r_max_lon - r_min_lon) / float(base_w)
        deg_y = (r_max_lat - r_min_lat) / float(base_h)

        c_from = max(10, year_from - 2000)
        c_to = min(25, year_to - 2000)
        if c_from > c_to:
            return self._get_empty_png()

        r_start = max(0, int(math.floor((r_max_lat - max_lat) / deg_y)) - 1)
        r_end = min(base_h, int(math.ceil((r_max_lat - min_lat) / deg_y)) + 1)
        c_start = max(0, int(math.floor((min_lon - r_min_lon) / deg_x)) - 1)
        c_end = min(base_w, int(math.ceil((max_lon - r_min_lon) / deg_x)) + 1)

        mask = (
            (self._nz_code >= c_from)
            & (self._nz_code <= c_to)
            & (self._nz_r >= r_start)
            & (self._nz_r < r_end)
            & (self._nz_c >= c_start)
            & (self._nz_c < c_end)
        )
        if not np.any(mask):
            buf = BytesIO()
            Image.new("RGBA", (width, height), (0, 0, 0, 0)).save(buf, format="PNG", optimize=False)
            return buf.getvalue()

        mr = self._nz_r[mask]
        mc = self._nz_c[mask]
        mcodes = self._nz_code[mask]

        lons = r_min_lon + (mc.astype(np.float64) + 0.5) * deg_x
        lats = r_max_lat - (mr.astype(np.float64) + 0.5) * deg_y

        ox = np.floor((lons - min_lon) / (max_lon - min_lon) * width).astype(np.int32)
        oy = np.floor((max_lat - lats) / (max_lat - min_lat) * height).astype(np.int32)
        in_view = (ox >= 0) & (ox < width) & (oy >= 0) & (oy < height)
        if not np.any(in_view):
            buf = BytesIO()
            Image.new("RGBA", (width, height), (0, 0, 0, 0)).save(buf, format="PNG", optimize=False)
            return buf.getvalue()

        ox = ox[in_view]
        oy = oy[in_view]
        mcodes = mcodes[in_view]

        code_grid = np.zeros((height, width), dtype=np.uint8)
        np.maximum.at(code_grid, (oy, ox), mcodes)

        rgba = np.zeros((height, width, 4), dtype=np.uint8)
        early = (code_grid >= 10) & (code_grid <= 14)
        mid = (code_grid >= 15) & (code_grid <= 19)
        recent = (code_grid >= 20) & (code_grid <= 25)

        rgba[early] = self.epoch_colors["early"]
        rgba[mid] = self.epoch_colors["mid"]
        rgba[recent] = self.epoch_colors["recent"]

        buf = BytesIO()
        Image.fromarray(rgba, mode="RGBA").save(buf, format="PNG", optimize=False)
        return buf.getvalue()
