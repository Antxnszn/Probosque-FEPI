import asyncio
import logging
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query, Response, status

from app.schemas.forest import (
    ForestMetadataResponse,
    RegionSummary,
    RegionDetail,
    AnnualStatsResponse,
    LossStatsResponse,
    TransitionStatsResponse,
    MunicipalChangeMapResponse,
    LayerSpec,
    FireLossStatsResponse,
    MunicipalFireSummaryResponse,
    ActiveFiresResponse,
    FireWeatherResponse,
)
from app.services.forest_service import (
    forest_service,
    ForestRegionNotFoundError,
    ForestServiceUnavailableError,
    MVP_MIN_YEAR,
    MVP_MAX_YEAR,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/forest", tags=["Forest Viewer"])


def _raise_service_unavailable(exc: Exception) -> None:
    logger.warning("Forest viewer service unavailable: %s", exc)
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={
            "data_status": "unavailable",
            "message": "El servicio de datos territoriales no se encuentra disponible temporalmente.",
        },
    )


def _raise_region_not_found(exc: Exception) -> None:
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=str(exc),
    )


@router.get("/metadata", response_model=ForestMetadataResponse)
async def get_forest_metadata():
    """
    Returns platform metadata: available years, sources, legend classes, and grouping versions.
    """
    return forest_service.get_metadata()


@router.get("/regions", response_model=List[RegionSummary])
async def list_regions(type: Optional[str] = Query("municipality")):
    """
    Lists official regions ('municipality', 'state', or 'all') with INEGI codes, names, areas, and bboxes.
    """
    return forest_service.get_regions(region_type=type)


@router.get("/regions/{region_id}", response_model=RegionDetail)
async def get_region_detail(region_id: str):
    """
    Gets detailed information for a region, including bounds, center, and geometry.
    """
    detail = forest_service.get_region_detail(region_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Region '{region_id}' not found in official Marco Geoestadístico.",
        )
    return detail


@router.get("/geojson/state")
async def get_state_geojson(simplified: bool = Query(True)):
    """
    Returns official GeoJSON geometry of Estado de México perimeter.
    """
    return await asyncio.to_thread(forest_service.get_state_geojson, simplified)


@router.get("/geojson/municipalities")
async def get_municipalities_geojson(simplified: bool = Query(True)):
    """
    Returns official GeoJSON FeatureCollection of all 125 municipalities.
    """
    return await asyncio.to_thread(forest_service.get_municipalities_geojson, simplified)


@router.get("/layers", response_model=List[LayerSpec])
async def get_layers(
    indicator: Optional[str] = Query(None),
    year: Optional[int] = Query(None, ge=MVP_MIN_YEAR, le=MVP_MAX_YEAR),
    pair_year: Optional[int] = Query(None, ge=MVP_MIN_YEAR, le=MVP_MAX_YEAR),
    diff_filter: str = Query("all", pattern="^(all|loss|gain)$"),
):
    """
    Returns available raster/vector map layers and their tile strategy for validated MVP years (2010-2025).
    Supports indicator='land_cover', 'tree_cover_loss', and 'transitions' (with pair_year < year).
    """
    try:
        return await forest_service.get_layers_async(
            indicator=indicator, year=year, pair_year=pair_year, diff_filter=diff_filter
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except ForestServiceUnavailableError as exc:
        _raise_service_unavailable(exc)


@router.get("/tiles/transitions/{year_from}/{year_to}/{z}/{x}/{y}.png")
async def get_transition_diff_tile(
    year_from: int,
    year_to: int,
    z: int,
    x: int,
    y: int,
    filter: str = Query("all", pattern="^(all|loss|gain)$"),
):
    """
    Serves high-contrast recolored 256x256 RGBA PNG XYZ tiles showing only pixels
    that changed between year_from and year_to (MapBiomas Coleccion 1.0), with
    unchanged terrain strictly transparent.
    """
    if year_from < MVP_MIN_YEAR or year_to > MVP_MAX_YEAR or year_from >= year_to:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Requires {MVP_MIN_YEAR} <= year_from < year_to <= {MVP_MAX_YEAR}.",
        )
    png_bytes = await forest_service.render_transition_diff_tile_async(
        year_from=year_from, year_to=year_to, z=z, x=x, y=y, diff_filter=filter
    )
    if png_bytes is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Transition diff tile service temporarily unavailable.",
        )
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=21600"},
    )


@router.get("/tiles/tree-cover-loss/{year}/{z}/{x}/{y}.png")
async def get_hansen_loss_tile(
    year: int,
    z: int,
    x: int,
    y: int,
):
    """
    Serves permanent self-hosted 256x256 RGBA PNG XYZ tiles for UMD Hansen GFC v1.13
    gross tree cover loss (canopy cover >= 30%) up to the requested year (2010-2025).
    """
    if year < MVP_MIN_YEAR or year > MVP_MAX_YEAR:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"year must be between {MVP_MIN_YEAR} and {MVP_MAX_YEAR}.",
        )
    png_bytes = await forest_service.render_hansen_tile_async(year=year, z=z, x=x, y=y)
    if png_bytes is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Hansen GFC v1.13 raster product has not been ingested yet.",
        )
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/stats/annual", response_model=AnnualStatsResponse)
async def get_annual_stats(
    region_id: str = Query(..., description="INEGI code of municipality (e.g. '15110' for Valle de Bravo) or '15' for State"),
    from_year: int = Query(MVP_MIN_YEAR, alias="from", ge=MVP_MIN_YEAR, le=MVP_MAX_YEAR),
    to_year: int = Query(MVP_MAX_YEAR, alias="to", ge=MVP_MIN_YEAR, le=MVP_MAX_YEAR),
):
    """
    Returns annual land cover surface per class for the selected region (2010-2025).
    """
    if from_year > to_year:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="from_year must be less than or equal to to_year.",
        )
    try:
        return await forest_service.get_annual_stats_async(region_id, from_year, to_year)
    except ForestRegionNotFoundError as exc:
        _raise_region_not_found(exc)
    except ForestServiceUnavailableError as exc:
        _raise_service_unavailable(exc)


@router.get("/stats/loss", response_model=LossStatsResponse)
async def get_loss_stats(
    region_id: str = Query(..., description="INEGI code of municipality or state"),
    from_year: int = Query(MVP_MIN_YEAR, alias="from", ge=MVP_MIN_YEAR, le=MVP_MAX_YEAR),
    to_year: int = Query(MVP_MAX_YEAR, alias="to", ge=MVP_MIN_YEAR, le=MVP_MAX_YEAR),
):
    """
    Returns gross tree cover loss series (Hansen GFC v1.13) with scientific disclaimer (2010-2025).
    """
    if from_year > to_year:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="from_year must be less than or equal to to_year.",
        )
    try:
        return await forest_service.get_loss_stats_async(region_id, from_year, to_year)
    except ForestRegionNotFoundError as exc:
        _raise_region_not_found(exc)
    except ForestServiceUnavailableError as exc:
        _raise_service_unavailable(exc)


@router.get("/stats/transitions", response_model=TransitionStatsResponse)
async def get_transition_stats(
    region_id: str = Query(..., description="INEGI code of municipality or state"),
    from_year: int = Query(MVP_MIN_YEAR, alias="from", ge=MVP_MIN_YEAR, le=MVP_MAX_YEAR),
    to_year: int = Query(MVP_MAX_YEAR, alias="to", ge=MVP_MIN_YEAR, le=MVP_MAX_YEAR),
):
    """
    Returns land cover transition matrix between two selected years (2010-2025).
    """
    if from_year >= to_year:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="from_year must be strictly less than to_year for transition analysis.",
        )
    try:
        return await forest_service.get_transition_stats_async(region_id, from_year, to_year)
    except ForestRegionNotFoundError as exc:
        _raise_region_not_found(exc)
    except ForestServiceUnavailableError as exc:
        _raise_service_unavailable(exc)


@router.get("/stats/municipal-changes", response_model=MunicipalChangeMapResponse)
async def get_municipal_changes(
    from_year: int = Query(MVP_MIN_YEAR, alias="from", ge=MVP_MIN_YEAR, le=MVP_MAX_YEAR),
    to_year: int = Query(MVP_MAX_YEAR, alias="to", ge=MVP_MIN_YEAR, le=MVP_MAX_YEAR),
):
    """
    Returns municipal-level forest cover change classification between two years (HU-VIS-11).
    """
    if from_year >= to_year:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="from_year must be strictly less than to_year for change highlight.",
        )
    try:
        return await forest_service.get_municipal_changes_async(from_year, to_year)
    except ForestServiceUnavailableError as exc:
        _raise_service_unavailable(exc)


@router.get("/tiles/fire-loss/{year}/{z}/{x}/{y}.png")
async def get_umd_fire_loss_tile(
    year: int,
    z: int,
    x: int,
    y: int,
):
    """
    Serves permanent self-hosted 256x256 RGBA PNG XYZ tiles for UMD/GLAD v1.13
    tree cover loss directly caused by forest fires (canopy cover >= 30%) up to year (2010-2025).
    """
    if year < MVP_MIN_YEAR or year > MVP_MAX_YEAR:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"year must be between {MVP_MIN_YEAR} and {MVP_MAX_YEAR}.",
        )
    png_bytes = await forest_service.render_fire_loss_tile_async(year=year, z=z, x=x, y=y)
    if png_bytes is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="UMD Fire Loss v1.13 raster product has not been ingested yet.",
        )
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/fires/overlay.png")
async def get_fire_zones_overlay_png(
    from_year: int = Query(MVP_MIN_YEAR, alias="from", ge=MVP_MIN_YEAR, le=MVP_MAX_YEAR),
    to_year: int = Query(MVP_MAX_YEAR, alias="to", ge=MVP_MIN_YEAR, le=MVP_MAX_YEAR),
    min_lon: float = Query(-100.62, ge=-102.5, le=-97.0),
    min_lat: float = Query(18.36, ge=17.5, le=21.0),
    max_lon: float = Query(-98.59, ge=-102.5, le=-97.0),
    max_lat: float = Query(20.29, ge=17.5, le=21.0),
    w: int = Query(960, ge=64, le=1600),
    h: int = Query(780, ge=64, le=1600),
):
    """
    Serves an exact transparent RGBA PNG overlay of all 30m fire-loss pixels (UMD/GLAD v1.13)
    in [from, to] aligned linearly to the requested WGS84 bounding box.
    """
    if from_year > to_year or min_lon >= max_lon or min_lat >= max_lat:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid year range or geographic bounding box.",
        )
    png_bytes = await forest_service.render_fire_overlay_async(
        year_from=from_year,
        year_to=to_year,
        min_lon=min_lon,
        min_lat=min_lat,
        max_lon=max_lon,
        max_lat=max_lat,
        width=w,
        height=h,
    )
    if png_bytes is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="UMD Fire Loss v1.13 raster product has not been ingested yet.",
        )
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/stats/fires", response_model=FireLossStatsResponse)
async def get_fire_loss_stats(
    region_id: str = Query(..., description="INEGI code of municipality (e.g. '15110') or '15' for State"),
    from_year: int = Query(MVP_MIN_YEAR, alias="from", ge=MVP_MIN_YEAR, le=MVP_MAX_YEAR),
    to_year: int = Query(MVP_MAX_YEAR, alias="to", ge=MVP_MIN_YEAR, le=MVP_MAX_YEAR),
):
    """
    Returns annual tree cover loss due to forest fires (UMD/GLAD v1.13, Tyukavina et al., 2022)
    contrasted with non-fire canopy loss and total Hansen gross loss (2010-2025).
    """
    if from_year > to_year:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="from_year must be less than or equal to to_year.",
        )
    try:
        return await forest_service.get_fire_loss_stats_async(region_id, from_year, to_year)
    except ForestRegionNotFoundError as exc:
        _raise_region_not_found(exc)
    except ForestServiceUnavailableError as exc:
        _raise_service_unavailable(exc)


@router.get("/stats/municipal-fires", response_model=MunicipalFireSummaryResponse)
async def get_municipal_fire_summary(
    from_year: int = Query(MVP_MIN_YEAR, alias="from", ge=MVP_MIN_YEAR, le=MVP_MAX_YEAR),
    to_year: int = Query(MVP_MAX_YEAR, alias="to", ge=MVP_MIN_YEAR, le=MVP_MAX_YEAR),
):
    """
    Returns aggregated forest fire canopy loss across all 125 official Estado de México
    municipalities for the selected period (2010-2025).
    """
    if from_year > to_year:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="from_year must be less than or equal to to_year.",
        )
    try:
        return await forest_service.get_municipal_fire_summary_async(from_year, to_year)
    except ForestServiceUnavailableError as exc:
        _raise_service_unavailable(exc)


@router.get("/fires/active", response_model=ActiveFiresResponse)
async def get_active_thermal_fires(
    window: str = Query("7d", pattern="^(24h|48h|7d)$"),
    region_id: str = Query("15", description="INEGI code of municipality or '15' for State"),
):
    """
    Returns near-real-time satellite thermal anomalies (NASA FIRMS VIIRS 375 m & MODIS 1 km)
    spatially clipped to Estado de México's 125 official INEGI municipal boundaries.
    """
    try:
        return await forest_service.get_active_fires_async(window=window, region_id=region_id)
    except ForestRegionNotFoundError as exc:
        _raise_region_not_found(exc)


@router.get("/fires/weather", response_model=FireWeatherResponse)
async def get_fire_weather_conditions(
    region_id: str = Query("15", description="INEGI code of municipality or '15' for State"),
):
    """
    Returns live surface meteorological observations (temperature, relative humidity, 10 m wind,
    vapour pressure deficit, 7-day accumulated rain) and fire-spread propensity for the region.
    """
    try:
        return await forest_service.get_fire_weather_async(region_id=region_id)
    except ForestRegionNotFoundError as exc:
        _raise_region_not_found(exc)
