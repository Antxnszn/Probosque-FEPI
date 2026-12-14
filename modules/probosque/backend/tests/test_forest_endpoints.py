import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app


@pytest.mark.asyncio
async def test_get_forest_metadata():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res = await ac.get("/api/v1/forest/metadata")
        assert res.status_code == 200
        data = res.json()
        assert data["state_code"] == "15"
        assert data["municipalities_count"] == 125
        assert 2010 in data["years_available"]
        assert 2025 in data["years_available"]
        assert "mapbiomas_mexico" in data["sources"]
        assert data["sources"]["mapbiomas_mexico"]["license"] == "CC BY 4.0"
        assert "hansen_gfc" in data["sources"]
        assert "inegi_marco_geoestadistico" in data["sources"]
        assert data["sources"]["inegi_marco_geoestadistico"]["collection_version"] == "Diciembre 2023"
        assert "esri_basemaps" in data["sources"]
        assert len(data["legend_classes"]) == 17
        assert data["methodological_decision"] is not None
        temperate_forest = next((c for c in data["legend_classes"] if c["code"] == 88), None)
        assert temperate_forest is not None
        assert temperate_forest["is_forest_approved"] is True
        assert temperate_forest["is_native_forest"] is True
        plantation = next((c for c in data["legend_classes"] if c["code"] == 9), None)
        assert plantation is not None
        assert plantation["is_forest_approved"] is True
        assert plantation["is_native_forest"] is False


@pytest.mark.asyncio
async def test_list_municipalities():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res = await ac.get("/api/v1/forest/regions")
        assert res.status_code == 200
        regions = res.json()
        assert len(regions) == 125
        assert regions[0]["inegi_code"] == "15001"
        assert regions[-1]["inegi_code"] == "15125"
        for r in regions:
            assert len(r["bbox"]) == 4
            assert len(r["center"]) == 2
            assert r["area_ha"] > 0

        res_state = await ac.get("/api/v1/forest/regions?type=state")
        assert res_state.status_code == 200
        state_list = res_state.json()
        assert len(state_list) == 1
        assert state_list[0]["inegi_code"] == "15"

        res_all = await ac.get("/api/v1/forest/regions?type=all")
        assert res_all.status_code == 200
        assert len(res_all.json()) == 126


@pytest.mark.asyncio
async def test_get_region_detail_municipality_and_state():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Valle de Bravo (15110)
        res_valle = await ac.get("/api/v1/forest/regions/15110")
        assert res_valle.status_code == 200
        valle = res_valle.json()
        assert valle["name"] == "Valle de Bravo"
        assert valle["type"] == "municipality"
        assert valle["geometry"] is not None

        # State (15)
        res_state = await ac.get("/api/v1/forest/regions/15")
        assert res_state.status_code == 200
        state = res_state.json()
        assert state["name"] == "Estado de México"
        assert state["type"] == "state"


@pytest.mark.asyncio
async def test_get_geojson_layers():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res_state = await ac.get("/api/v1/forest/geojson/state")
        assert res_state.status_code == 200
        assert res_state.json()["type"] == "FeatureCollection"

        res_mun = await ac.get("/api/v1/forest/geojson/municipalities")
        assert res_mun.status_code == 200
        data_mun = res_mun.json()
        assert data_mun["type"] == "FeatureCollection"
        assert len(data_mun["features"]) == 125


@pytest.mark.asyncio
async def test_get_annual_stats_and_validation():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # 1. Ingested region: Valle de Bravo (15110)
        res = await ac.get("/api/v1/forest/stats/annual?region_id=15110&from=2010&to=2025")
        assert res.status_code == 200
        data = res.json()
        assert data["region_name"] == "Valle de Bravo"
        assert len(data["series"]) == 16
        assert data["data_status"] == "ready"
        # Check that 2010 and 2025 series contain real hectares
        s2010 = next((s for s in data["series"] if s["year"] == 2010), None)
        assert s2010 is not None
        c88_2010 = next((c for c in s2010["classes"] if c["code"] == 88), None)
        assert c88_2010 is not None and round(c88_2010["area_ha"]) == 32265
        assert round(s2010["total_forest_approved_ha"]) in (32265, 36906)

        s2025 = next((s for s in data["series"] if s["year"] == 2025), None)
        assert s2025 is not None
        c88_2025 = next((c for c in s2025["classes"] if c["code"] == 88), None)
        assert c88_2025 is not None and round(c88_2025["area_ha"]) == 32281
        assert round(s2025["total_forest_approved_ha"]) in (32281, 36743)
        assert s2025["native_forest_ha"] is not None
        assert s2025["plantation_forest_ha"] is not None
        assert s2025["nodata_area_ha"] is not None
        assert round(s2025["native_forest_ha"] + s2025["plantation_forest_ha"], 2) == round(
            s2025["total_forest_approved_ha"], 2
        )

        # 2. Ingested region: Acambay (15001) must return ready with full multitemporal series
        res_acambay = await ac.get("/api/v1/forest/stats/annual?region_id=15001&from=2010&to=2025")
        assert res_acambay.status_code == 200
        assert res_acambay.json()["data_status"] == "ready"
        assert len(res_acambay.json()["series"]) == 16

        # 3. Unknown region (e.g. 99999) must return honest 404, while valid aliases ('edomex', '110') normalize cleanly
        res_unknown = await ac.get("/api/v1/forest/stats/annual?region_id=99999&from=2010&to=2025")
        assert res_unknown.status_code == 404

        res_alias = await ac.get("/api/v1/forest/stats/annual?region_id=edomex&from=2010&to=2025")
        assert res_alias.status_code == 200
        assert res_alias.json()["region_id"] == "15"
        assert res_alias.json()["data_status"] == "ready"

        # 4. Invalid date range
        res_invalid = await ac.get("/api/v1/forest/stats/annual?region_id=15110&from=2025&to=2010")
        assert res_invalid.status_code == 400


@pytest.mark.asyncio
async def test_get_loss_stats():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res = await ac.get("/api/v1/forest/stats/loss?region_id=15110&from=2010&to=2025")
        assert res.status_code == 200
        data = res.json()
        assert "scientific_disclaimer" in data
        assert len(data["series"]) == 16


@pytest.mark.asyncio
async def test_get_layers(monkeypatch):
    from app.services.forest_service import forest_service

    async def _mock_live_tile(year: int):
        return f"https://earthengine.googleapis.com/v1/projects/earthengine-legacy/maps/mock-{year}/tiles/{{z}}/{{x}}/{{y}}"

    monkeypatch.setattr(forest_service, "_fetch_live_tile_url_async", _mock_live_tile)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res = await ac.get("/api/v1/forest/layers?year=2025")
        assert res.status_code == 200
        layers = res.json()
        assert len(layers) >= 2
        lc_layer = next((l for l in layers if l["indicator"] == "land_cover"), None)
        assert lc_layer is not None
        assert lc_layer["status"] == "ready"
        assert lc_layer["tile_url_template"] is not None
        assert "earthengine.googleapis.com" in lc_layer["tile_url_template"]


@pytest.mark.asyncio
async def test_year_validation_enforces_mvp_window():
    """RN-02 / H-06: Endpoints must reject years outside the official 2010-2025 MVP range."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res_before = await ac.get("/api/v1/forest/layers?year=2009")
        assert res_before.status_code == 422

        res_after = await ac.get("/api/v1/forest/layers?year=2026")
        assert res_after.status_code == 422

        res_annual_out = await ac.get("/api/v1/forest/stats/annual?region_id=15110&from=1999&to=2025")
        assert res_annual_out.status_code == 422


@pytest.mark.asyncio
async def test_database_outage_returns_honest_503(monkeypatch):
    """RN-08 / H-08: Database failures must emit HTTP 503 instead of masking as pending_ingest."""
    from sqlalchemy.exc import OperationalError

    def _broken_session():
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    monkeypatch.setattr("app.services.forest_service.SyncSessionLocal", _broken_session)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res_annual = await ac.get("/api/v1/forest/stats/annual?region_id=15110&from=2010&to=2025")
        assert res_annual.status_code == 503
        detail = res_annual.json()["detail"]
        assert detail["data_status"] == "unavailable"
        assert "reason" not in detail  # Never expose internal SQLAlchemy stack/messages

        res_loss = await ac.get("/api/v1/forest/stats/loss?region_id=15110&from=2010&to=2025")
        assert res_loss.status_code == 503

        res_trans = await ac.get("/api/v1/forest/stats/transitions?region_id=15110&from=2010&to=2025")
        assert res_trans.status_code == 503

        res_mun_chg = await ac.get("/api/v1/forest/stats/municipal-changes?from=2010&to=2025")
        assert res_mun_chg.status_code == 503


@pytest.mark.asyncio
async def test_layers_upstream_failure_marks_unavailable_and_negative_caches(monkeypatch):
    """H-06 / RN-08: Upstream tile failure with no fresh DB token marks layer unavailable and caches failure."""
    import httpx
    from app.services.forest_service import forest_service

    forest_service._tile_cache.clear()
    forest_service._tile_failure_cache.clear()
    calls = {"count": 0}

    class MockFailClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url, headers=None):
            calls["count"] += 1
            raise httpx.ConnectTimeout("Upstream timeout")

    monkeypatch.setattr(httpx, "AsyncClient", MockFailClient)
    monkeypatch.setattr(forest_service, "_get_fresh_db_raster_product", lambda ind, yr, now: None)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res1 = await ac.get("/api/v1/forest/layers?indicator=land_cover&year=2024")
        assert res1.status_code == 200
        assert res1.json()[0]["status"] == "unavailable"
        assert calls["count"] == 1

        # Second immediate call hits negative cache without hitting upstream again
        res2 = await ac.get("/api/v1/forest/layers?indicator=land_cover&year=2024")
        assert res2.status_code == 200
        assert res2.json()[0]["status"] == "unavailable"
        assert calls["count"] == 1

    forest_service._tile_failure_cache.clear()


@pytest.mark.asyncio
async def test_transition_stats_and_municipal_changes():
    """HU-VIS-11 / HU-VIS-12 / RN-15: Verify transition matrix persistence, no-data exclusion, and municipal changes."""
    from datetime import datetime, timezone
    from app.database import SyncSessionLocal
    from app.models.forest import DataSource, RegionTransitionStat

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # 1. Invalid order (from >= to) returns 400
        res_bad = await ac.get("/api/v1/forest/stats/transitions?region_id=15110&from=2025&to=2010")
        assert res_bad.status_code == 400

        # 2. Municipal changes endpoint returns 125 municipalities classified from real ingested data
        res_mun_chg = await ac.get("/api/v1/forest/stats/municipal-changes?from=2010&to=2025")
        assert res_mun_chg.status_code == 200
        chg_payload = res_mun_chg.json()
        assert chg_payload["data_status"] == "ready"
        assert len(chg_payload["items"]) == 125
        valle_chg = next((i for i in chg_payload["items"] if i["region_id"] == "15110"), None)
        assert valle_chg is not None
        assert valle_chg["change_category"] in ("loss", "gain", "stable")

        # 3. Seed and clean up a test transition pair (2011 -> 2012) to verify matrix calculation & class 27 exclusion
        session = SyncSessionLocal()
        inserted_ids = []
        try:
            ds = session.query(DataSource).filter_by(key="mapbiomas_mexico").first()
            assert ds is not None
            r1 = RegionTransitionStat(
                region_id="15110",
                source_id=ds.id,
                year_from=2011,
                year_to=2012,
                class_from=88,
                class_to=88,
                area_ha=32000.0,
                valid_common_area_ha=32150.0,
                excluded_nodata_ha=12.5,
                processing_version="pytest-v1",
                created_at=datetime.now(timezone.utc),
            )
            r2 = RegionTransitionStat(
                region_id="15110",
                source_id=ds.id,
                year_from=2011,
                year_to=2012,
                class_from=88,
                class_to=24,
                area_ha=150.0,
                valid_common_area_ha=32150.0,
                excluded_nodata_ha=12.5,
                processing_version="pytest-v1",
                created_at=datetime.now(timezone.utc),
            )
            session.add_all([r1, r2])
            session.commit()
            inserted_ids = [r1.id, r2.id]

            res_ready = await ac.get("/api/v1/forest/stats/transitions?region_id=15110&from=2011&to=2012")
            assert res_ready.status_code == 200
            t_data = res_ready.json()
            assert t_data["data_status"] == "ready"
            assert t_data["changed_area_ha"] == 150.0
            assert t_data["unchanged_area_ha"] == 32000.0
            assert t_data["excluded_nodata_ha"] == 12.5
            assert len(t_data["transitions"]) == 2
        finally:
            if inserted_ids:
                session.query(RegionTransitionStat).filter(RegionTransitionStat.id.in_(inserted_ids)).delete(
                    synchronize_session=False
                )
                session.commit()
            session.close()


@pytest.mark.asyncio
async def test_hansen_loss_stats_and_layer_persistence():
    """HU-VIS-09 / HU-VIS-16 / RN-05 / RN-06: Verify Hansen GFC v1.13 loss persistence, disclaimer, and layer."""
    from datetime import datetime, timezone
    from app.database import SyncSessionLocal
    from app.models.forest import DataSource, RasterProduct, RegionLossStat

    session = SyncSessionLocal()
    created_ds_id = None
    loss_ids = []
    rp_id = None

    try:
        ds = session.query(DataSource).filter_by(key="hansen_gfc").first()
        if not ds:
            ds = DataSource(
                key="hansen_gfc",
                provider="Hansen / UMD / GLAD / Google",
                product="Global Forest Change v1.13",
                collection_version="v1.13",
                asset_id="UMD/hansen/global_forest_change_2025_v1_13",
                first_year=2000,
                last_year=2025,
                resolution_m=30.0,
                license="CC BY 4.0",
                citation="Hansen et al. (2013)",
                ingest_status="ready",
            )
            session.add(ds)
            session.flush()
            created_ds_id = ds.id

        now = datetime.now(timezone.utc)
        l1 = RegionLossStat(
            region_id="15110",
            source_id=ds.id,
            year=2020,
            canopy_threshold_pct=30,
            gross_loss_ha=42.5,
            processing_version="pytest-hansen-v1",
            created_at=now,
        )
        l2 = RegionLossStat(
            region_id="15110",
            source_id=ds.id,
            year=2024,
            canopy_threshold_pct=30,
            gross_loss_ha=17.5,
            processing_version="pytest-hansen-v1",
            created_at=now,
        )
        rp = RasterProduct(
            source_id=ds.id,
            indicator="tree_cover_loss",
            year=2024,
            region_scope="15",
            processing_version="pytest-hansen-v1",
            tile_strategy="xyz",
            tile_url_template="https://earthengine.googleapis.com/v1/projects/mock-hansen/tiles/{z}/{x}/{y}",
            status="ready",
            produced_at=now,
        )
        session.add_all([l1, l2, rp])
        session.commit()
        loss_ids = [l1.id, l2.id]
        rp_id = rp.id

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            res_loss = await ac.get("/api/v1/forest/stats/loss?region_id=15110&from=2010&to=2025")
            assert res_loss.status_code == 200
            l_data = res_loss.json()
            assert l_data["data_status"] == "ready"
            assert l_data["canopy_threshold_pct"] == 30
            assert l_data["total_period_loss_ha"] == 60.0
            assert "NO equivale" in l_data["scientific_disclaimer"]

            res_lyr = await ac.get("/api/v1/forest/layers?indicator=tree_cover_loss&year=2024")
            assert res_lyr.status_code == 200
            lyrs = res_lyr.json()
            assert len(lyrs) == 1
            assert lyrs[0]["status"] == "ready"
            assert lyrs[0]["tile_url_template"] is not None
    finally:
        if loss_ids:
            session.query(RegionLossStat).filter(RegionLossStat.id.in_(loss_ids)).delete(synchronize_session=False)
        if rp_id:
            session.query(RasterProduct).filter(RasterProduct.id == rp_id).delete(synchronize_session=False)
        if created_ds_id:
            session.query(DataSource).filter(DataSource.id == created_ds_id).delete(synchronize_session=False)
        session.commit()
        session.close()


@pytest.mark.asyncio
async def test_transitions_pixel_layer_and_partial_db_isolation(monkeypatch):
    """HU-VIS-11 & A-02: Pixel-level transitions layer works and DB failure on Hansen does not crash land_cover."""
    from app.services.forest_service import forest_service, ForestServiceUnavailableError

    async def _mock_lc_tile(year: int):
        return f"https://earthengine.googleapis.com/v1/projects/mapbiomas/maps/mock-lc-{year}/tiles/{{z}}/{{x}}/{{y}}"

    async def _mock_trans_tile(y_from: int, y_to: int):
        return f"https://earthengine.googleapis.com/v1/projects/mapbiomas/maps/mock-tr-{y_from}-{y_to}/tiles/{{z}}/{{x}}/{{y}}"

    def _broken_db_raster(indicator: str, year: int, now):
        raise ForestServiceUnavailableError("simulated db outage")

    monkeypatch.setattr(forest_service, "_fetch_live_tile_url_async", _mock_lc_tile)
    monkeypatch.setattr(forest_service, "_fetch_live_transition_tile_url_async", _mock_trans_tile)
    monkeypatch.setattr(forest_service, "_get_fresh_db_raster_product", _broken_db_raster)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res_all = await ac.get("/api/v1/forest/layers?year=2025")
        assert res_all.status_code == 200
        items = {item["indicator"]: item for item in res_all.json()}
        assert items["land_cover"]["status"] == "ready"
        assert items["tree_cover_loss"]["status"] == "unavailable"

        res_tr = await ac.get("/api/v1/forest/layers?indicator=transitions&year=2025&pair_year=2010")
        assert res_tr.status_code == 200
        tr_layers = res_tr.json()
        assert len(tr_layers) == 1
        assert tr_layers[0]["indicator"] == "transitions"
        assert tr_layers[0]["status"] == "ready"
        assert tr_layers[0]["pair_year"] == 2010
        assert tr_layers[0]["tile_strategy"] == "local_xyz"
        assert "/api/v1/forest/tiles/transitions/2010/2025/" in tr_layers[0]["tile_url_template"]
        assert len(tr_layers[0]["legend"]) == 5
        assert all(item["color"] != "#FF0000" for item in tr_layers[0]["legend"])

        res_tr_loss = await ac.get("/api/v1/forest/layers?indicator=transitions&year=2025&pair_year=2010&diff_filter=loss")
        assert res_tr_loss.status_code == 200
        assert "filter=loss" in res_tr_loss.json()[0]["tile_url_template"]
        assert len(res_tr_loss.json()[0]["legend"]) == 2

        res_bad_trans_tile = await ac.get("/api/v1/forest/tiles/transitions/2025/2010/9/113/228.png")
        assert res_bad_trans_tile.status_code == 422

        res_bad_tile_yr = await ac.get("/api/v1/forest/tiles/tree-cover-loss/2026/9/113/228.png")
        assert res_bad_tile_yr.status_code == 422


def test_transition_tile_recolor_filters_and_removes_garish_red():
    """Verify transition tile recoloring maps #ff0000 -> #F59E0B and #06ff00 -> #00E5A0 with loss/gain filters."""
    from io import BytesIO
    import numpy as np
    from PIL import Image
    from app.services.forest_service import ForestService

    src = np.zeros((4, 4, 4), dtype=np.uint8)
    src[0, 0] = (255, 0, 0, 255)   # MapBiomas loss (#ff0000)
    src[0, 1] = (6, 255, 0, 255)   # MapBiomas recovery (#06ff00)
    buf = BytesIO()
    Image.fromarray(src, mode="RGBA").save(buf, format="PNG")
    raw_png = buf.getvalue()

    recolored_all = np.array(Image.open(BytesIO(ForestService._recolor_transition_tile_png(raw_png, "all"))))
    assert tuple(recolored_all[0, 0, :3]) == (245, 158, 11)   # #F59E0B amber-gold
    assert tuple(recolored_all[0, 1, :3]) == (0, 229, 160)    # #00E5A0 mint-emerald
    assert recolored_all[1, 1, 3] == 0                        # unchanged remains transparent

    recolored_loss = np.array(Image.open(BytesIO(ForestService._recolor_transition_tile_png(raw_png, "loss"))))
    assert recolored_loss[0, 0, 3] > 0
    assert recolored_loss[0, 1, 3] == 0

    recolored_gain = np.array(Image.open(BytesIO(ForestService._recolor_transition_tile_png(raw_png, "gain"))))
    assert recolored_gain[0, 0, 3] == 0
    assert recolored_gain[0, 1, 3] > 0


@pytest.mark.asyncio
async def test_mapbiomas_404_auto_discovers_rotated_keys(monkeypatch):
    """When MapBiomas rotates subtheme/legend keys (404), ForestService discovers active keys via /legends."""
    import httpx
    from app.services.forest_service import forest_service

    forest_service._tile_cache.clear()
    forest_service._tile_failure_cache.clear()
    original_keys = dict(forest_service._mapbiomas_keys)
    forest_service._mapbiomas_keys["land_cover"] = ("old_coverage_key", "old_legend_key")

    class FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload

        def json(self):
            return self._payload

    class MockClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url, headers=None):
            if "/legends" in url:
                return FakeResp(
                    200,
                    {
                        "legends": [
                            {
                                "key": "new-cov-legend",
                                "order": 0,
                                "name": {"es-ES": "Cobertura", "en-US": "Coverage"},
                                "subtheme": {"key": "new-col_coverage"},
                            }
                        ]
                    },
                )
            if "subthemeKey=new-col_coverage" in url and "legendKey=new-cov-legend" in url:
                return FakeResp(
                    200,
                    {"url": "https://earthengine.googleapis.com/v1/projects/mapbiomas/maps/new-2025/tiles/{z}/{x}/{y}"},
                )
            return FakeResp(404, {"message": "Subtheme not found"})

    monkeypatch.setattr(httpx, "AsyncClient", MockClient)
    monkeypatch.setattr(forest_service, "_persist_raster_tile_url", lambda year, live_url, now: None)

    try:
        resolved = await forest_service._fetch_live_tile_url_async(2025)
        assert resolved == "https://earthengine.googleapis.com/v1/projects/mapbiomas/maps/new-2025/tiles/{z}/{x}/{y}"
        assert forest_service._mapbiomas_keys["land_cover"] == ("new-col_coverage", "new-cov-legend")
    finally:
        forest_service._tile_cache.clear()
        forest_service._tile_failure_cache.clear()
        forest_service._mapbiomas_keys.clear()
        forest_service._mapbiomas_keys.update(original_keys)


@pytest.mark.asyncio
async def test_fire_loss_stats_municipal_summary_and_tiles():
    """Verify UMD/GLAD v1.13 fire-driven tree cover loss stats, 125-municipality summary, and self-hosted tiles."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res_meta = await ac.get("/api/v1/forest/metadata")
        assert res_meta.status_code == 200
        assert "umd_fire_loss" in res_meta.json()["sources"]
        assert "nasa_firms" in res_meta.json()["sources"]

        res_valle = await ac.get("/api/v1/forest/stats/fires?region_id=15110&from=2010&to=2025")
        assert res_valle.status_code == 200
        f_data = res_valle.json()
        assert f_data["data_status"] == "ready"
        assert f_data["region_name"] == "Valle de Bravo"
        assert len(f_data["series"]) == 16
        assert f_data["total_period_fire_loss_ha"] > 0
        assert "Tyukavina" in f_data["scientific_disclaimer"]

        for yr_row in f_data["series"]:
            assert yr_row["fire_loss_ha"] <= yr_row["total_gross_loss_ha"] + 1e-3
            assert round(yr_row["fire_loss_ha"] + yr_row["non_fire_loss_ha"], 2) == round(
                yr_row["total_gross_loss_ha"], 2
            )

        res_bad_range = await ac.get("/api/v1/forest/stats/fires?region_id=15110&from=2025&to=2010")
        assert res_bad_range.status_code == 400

        res_unknown = await ac.get("/api/v1/forest/stats/fires?region_id=99999&from=2010&to=2025")
        assert res_unknown.status_code == 404

        res_mun = await ac.get("/api/v1/forest/stats/municipal-fires?from=2010&to=2025")
        assert res_mun.status_code == 200
        m_data = res_mun.json()
        assert m_data["data_status"] == "ready"
        assert len(m_data["items"]) == 125
        assert m_data["municipalities_with_fire_loss"] > 50

        res_layer = await ac.get("/api/v1/forest/layers?indicator=fire_loss&year=2025")
        assert res_layer.status_code == 200
        assert res_layer.json()[0]["status"] == "ready"

        res_tile = await ac.get("/api/v1/forest/tiles/fire-loss/2025/9/113/228.png")
        assert res_tile.status_code == 200
        assert res_tile.headers["content-type"] == "image/png"

        res_bad_tile = await ac.get("/api/v1/forest/tiles/fire-loss/2026/9/113/228.png")
        assert res_bad_tile.status_code == 422

        res_overlay = await ac.get(
            "/api/v1/forest/fires/overlay.png?from=2010&to=2025&min_lon=-100.62&min_lat=18.36&max_lon=-98.59&max_lat=20.29&w=320&h=260"
        )
        assert res_overlay.status_code == 200
        assert res_overlay.headers["content-type"] == "image/png"
        from io import BytesIO
        import numpy as np
        from PIL import Image
        overlay_arr = np.array(Image.open(BytesIO(res_overlay.content)).convert("RGBA"))
        assert overlay_arr.shape == (260, 320, 4)
        assert int(np.sum(overlay_arr[:, :, 3] > 0)) > 50

        res_bad_overlay = await ac.get("/api/v1/forest/fires/overlay.png?from=2025&to=2010")
        assert res_bad_overlay.status_code == 400


@pytest.mark.asyncio
async def test_active_firms_spatial_clip_and_weather_telemetry(monkeypatch):
    """Verify NASA FIRMS point-in-polygon clipping to Estado de Mexico and Open-Meteo surface propensity."""
    import httpx
    from app.services.fire_service import fire_monitor_helper

    fire_monitor_helper._firms_cache.clear()
    fire_monitor_helper._firms_fail_cache.clear()
    fire_monitor_helper._weather_cache.clear()

    # One hotspot inside Valle de Bravo (19.1885, -100.1045) and one outside Edomex (CDMX: 19.4326, -99.1332)
    sample_csv = (
        "latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,confidence,version,bright_ti5,frp,daynight\n"
        "19.1885,-100.1045,342.4,0.39,0.36,2026-12-11,1945,N20,high,2.0NRT,298.1,18.6,D\n"
        "19.4326,-99.1332,331.0,0.39,0.36,2026-12-11,1945,N20,nominal,2.0NRT,295.0,7.2,D\n"
    )

    class FakeResp:
        def __init__(self, status_code: int, text: str = "", json_data: dict | None = None):
            self.status_code = status_code
            self.text = text
            self._json = json_data or {}

        def json(self):
            return self._json

    class MockClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url, params=None, headers=None):
            if "J1_VIIRS_C2" in url:
                return FakeResp(200, text=sample_csv)
            if "firms.modaps" in url:
                return FakeResp(
                    200,
                    text="latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,confidence,version,bright_ti5,frp,daynight\n",
                )
            if "open-meteo.com" in url:
                return FakeResp(
                    200,
                    json_data={
                        "elevation": 1850.0,
                        "current": {
                            "time": "2026-12-14T12:00",
                            "temperature_2m": 26.4,
                            "relative_humidity_2m": 21.0,
                            "wind_speed_10m": 22.5,
                            "precipitation": 0.0,
                            "vapour_pressure_deficit": 2.45,
                        },
                        "daily": {"precipitation_sum": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]},
                    },
                )
            return FakeResp(404)

    monkeypatch.setattr(httpx, "AsyncClient", MockClient)

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            res_firms = await ac.get("/api/v1/forest/fires/active?window=7d&region_id=15110")
            assert res_firms.status_code == 200
            payload = res_firms.json()
            assert payload["data_status"] == "ready"
            assert payload["state_total_hotspots"] == 1  # CDMX point strictly excluded
            assert payload["region_hotspots_count"] == 1
            assert payload["hotspots"][0]["region_id"] == "15110"
            assert payload["hotspots"][0]["frp_mw"] == 18.6
            assert payload["hotspots"][0]["confidence"] == "high"

            res_weather = await ac.get("/api/v1/forest/fires/weather?region_id=15110")
            assert res_weather.status_code == 200
            w_data = res_weather.json()
            assert w_data["data_status"] == "ready"
            assert w_data["temperature_c"] == 26.4
            assert w_data["relative_humidity_pct"] == 21.0
            assert w_data["propensity_level"] in ("high", "extreme")
    finally:
        fire_monitor_helper._firms_cache.clear()
        fire_monitor_helper._firms_fail_cache.clear()
        fire_monitor_helper._weather_cache.clear()
