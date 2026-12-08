import { renderToStaticMarkup } from 'react-dom/server';

function assertTrue(condition: boolean, message: string): void {
  if (!condition) {
    throw new Error(`Assertion failed: ${message}`);
  }
}

import { ViewerHeader } from '../components/ViewerHeader';
import { ViewerSidebar } from '../components/ViewerSidebar';
import { SourceMetadataModal } from '../components/SourceMetadataModal';
import { ForestStatsPanel } from '../components/ForestStatsPanel';
import { ForestEvolutionChart } from '../components/ForestEvolutionChart';
import { ForestTransitionMatrix } from '../components/ForestTransitionMatrix';
import { ForestLossChart } from '../components/ForestLossChart';
import type {
  AnnualStatsResponse,
  ForestMetadata,
  LossStatsResponse,
  RegionSummary,
  TransitionStatsResponse,
} from '../types/forest';

const MOCK_MUNI: RegionSummary = {
  inegi_code: '15110',
  cve_mun: '110',
  name: 'Valle de Bravo',
  area_ha: 40059.9,
  bbox: [-100.25, 19.1, -99.95, 19.3],
  center: [19.19, -100.13],
};

const MOCK_METADATA: ForestMetadata = {
  application: 'Probosque Visor Forestal Multitemporal',
  state_code: '15',
  state_name: 'Estado de México',
  municipalities_count: 125,
  years_available: [2010, 2015, 2020, 2025],
  sources: {
    mapbiomas_mexico: {
      key: 'mapbiomas_mexico',
      provider: 'Iniciativa MapBiomas México',
      product: 'Colección 1.0',
      collection_version: '1.0',
      asset_id: 'asset-mb',
      first_year: 1985,
      last_year: 2025,
      mvp_first_year: 2010,
      mvp_last_year: 2025,
      resolution_m: 30,
      license: 'CC BY 4.0',
      citation: 'MapBiomas México Colección 1.0',
    },
    hansen_gfc: {
      key: 'hansen_gfc',
      provider: 'Hansen / UMD',
      product: 'Global Forest Change v1.13',
      collection_version: 'v1.13',
      asset_id: 'UMD/hansen',
      first_year: 2000,
      last_year: 2025,
      mvp_first_year: 2010,
      mvp_last_year: 2025,
      resolution_m: 30,
      license: 'CC BY 4.0',
      citation: 'Hansen et al. (2013)',
    },
    inegi_marco_geoestadistico: {
      key: 'inegi_mg',
      provider: 'INEGI',
      product: 'Marco Geoestadístico',
      collection_version: 'Diciembre 2023',
      asset_id: '794551067314',
      first_year: 2023,
      last_year: 2023,
      mvp_first_year: 2010,
      mvp_last_year: 2025,
      resolution_m: 30,
      license: 'Términos de Libre Uso MX / Datos Abiertos',
      citation: 'INEGI, Marco Geoestadístico, diciembre 2023',
    },
  },
  legend_classes: [
    {
      code: 88,
      name_es: 'Bosque templado',
      name_en: 'Temperate forest',
      hex_color: '#329c5a',
      is_forest: true,
      is_native_forest: true,
      is_forest_approved: true,
    },
    {
      code: 9,
      name_es: 'Plantación forestal',
      name_en: 'Forest plantation',
      hex_color: '#7a5900',
      is_forest: true,
      is_native_forest: false,
      is_forest_approved: true,
    },
    {
      code: 27,
      name_es: 'No observado',
      name_en: 'Not observed',
      hex_color: '#ffffff',
      is_forest: false,
      is_native_forest: false,
      is_forest_approved: false,
    },
  ],
  forest_grouping_version: 'probosque-v1.0',
  methodology_version: 'PROBOSQUE-VF-1.0',
};

export async function runForestViewerTests(): Promise<{ total: number; passed: number; failed: number }> {
  const cases: Array<{ name: string; fn: () => void }> = [
    {
      name: 'HU-VIS-01: ViewerHeader exposes public territory view without login buttons',
      fn: () => {
        const html = renderToStaticMarkup(
          <ViewerHeader
            onToggleSidebarMobile={() => {}}
            onOpenMetadataModal={() => {}}
            selectedMuniName="Valle de Bravo"
            selectedMuniCode="15110"
            onResetStateView={() => {}}
          />
        );
        assertTrue(html.includes('Valle de Bravo (15110)'), 'Expected municipality badge');
        assertTrue(html.includes('Centrar en Estado de México'), 'Expected state reset button');
        assertTrue(!html.includes('Acceso Institucional'), 'Should not render institutional login button');
        assertTrue(!html.includes('/login'), 'Should not link to /login');
      },
    },
    {
      name: 'HU-VIS-18 / H-11: SourceMetadataModal renders unified CC BY 4.0 and INEGI Diciembre 2023 metadata',
      fn: () => {
        const html = renderToStaticMarkup(
          <SourceMetadataModal isOpen={true} onClose={() => {}} metadata={MOCK_METADATA} />
        );
        assertTrue(html.includes('CC BY 4.0'), 'Expected CC BY 4.0 license');
        assertTrue(!html.includes('CC BY-SA 4.0'), 'Should not render outdated CC BY-SA 4.0');
        assertTrue(html.includes('Diciembre 2023'), 'Expected INEGI Diciembre 2023');
        assertTrue(html.includes('probosque-v1.0'), 'Expected probosque-v1.0 grouping version');
        assertTrue(html.includes('role="dialog"'), 'Expected accessible dialog role');
        assertTrue(html.includes('aria-modal="true"'), 'Expected aria-modal attribute');
        assertTrue(!html.includes('is_native_forest ='), 'Should not leak internal code identifiers');
      },
    },
    {
      name: 'HU-VIS-13 / HU-VIS-17 / H-09 / H-10: ForestStatsPanel labels Cobertura Forestal Aprobada, splits plantation, and computes real class 27 nodata',
      fn: () => {
        const stats: AnnualStatsResponse = {
          region_id: '15110',
          region_name: 'Valle de Bravo',
          indicator: 'land_cover_area_by_class',
          unit: 'ha',
          source: { key: 'mapbiomas_mexico' },
          data_status: 'ready',
          series: [
            {
              year: 2025,
              total_forest_approved_ha: 32500,
              native_forest_ha: 32280,
              plantation_forest_ha: 220,
              nodata_area_ha: 14.5,
              classes: [
                { code: 88, name_es: 'Bosque templado', hex_color: '#329c5a', area_ha: 32280, is_forest_approved: true, is_native_forest: true },
                { code: 9, name_es: 'Plantación forestal', hex_color: '#7a5900', area_ha: 220, is_forest_approved: true, is_native_forest: false },
                { code: 24, name_es: 'Área urbana', hex_color: '#d4271e', area_ha: 7546.5, is_forest_approved: false, is_native_forest: false },
                { code: 27, name_es: 'No observado', hex_color: '#ffffff', area_ha: 14.5, is_forest_approved: false, is_native_forest: false },
              ],
            },
          ],
        };

        const html = renderToStaticMarkup(
          <ForestStatsPanel
            selectedMunicipality={MOCK_MUNI}
            selectedYear={2025}
            activeIndicator="land_cover"
            annualStats={stats}
            lossStats={null}
            legendClasses={MOCK_METADATA.legend_classes}
            isExpanded={true}
            onOpenMetadataModal={() => {}}
          />
        );
        assertTrue(html.includes('Cobertura Forestal Aprobada'), 'Expected Cobertura Forestal Aprobada label');
        assertTrue(!html.includes('Bosque Nativo Aprobado'), 'Should not render Bosque Nativo Aprobado');
        assertTrue(!html.includes('100% verificado'), 'Should not render hardcoded 100% verificado');
        assertTrue(html.includes('Plantación aprobada (no nativo)'), 'Expected plantation distinction badge');
        assertTrue(html.includes('Área sin observación (no-data, clase 27)'), 'Expected real class 27 nodata metric');
      },
    },
    {
      name: 'HU-VIS-19 / H-08: ForestStatsPanel distinguishes HTTP 503 unavailable from pending_ingest',
      fn: () => {
        const unavailableStats: AnnualStatsResponse = {
          region_id: '15110',
          region_name: 'Valle de Bravo',
          indicator: 'land_cover_area_by_class',
          unit: 'ha',
          source: {},
          series: [],
          data_status: 'unavailable',
        };
        const htmlUnavailable = renderToStaticMarkup(
          <ForestStatsPanel
            selectedMunicipality={MOCK_MUNI}
            selectedYear={2025}
            activeIndicator="land_cover"
            annualStats={unavailableStats}
            lossStats={null}
            legendClasses={[]}
            onRetryStats={() => {}}
            onOpenMetadataModal={() => {}}
          />
        );
        assertTrue(htmlUnavailable.includes('Servicio estadístico no disponible temporalmente'), 'Expected unavailable message');
        assertTrue(htmlUnavailable.includes('Reintentar consulta'), 'Expected retry button');
        assertTrue(!htmlUnavailable.includes('en cola de ingesta'), 'Should not mask unavailable as pending_ingest');
      },
    },
    {
      name: 'HU-VIS-15: ForestEvolutionChart computes net change and guards zero baseline year',
      fn: () => {
        const zeroBaseSeries = [
          {
            year: 2010,
            total_forest_approved_ha: 0,
            classes: [{ code: 88, name_es: 'Bosque templado', hex_color: '#329c5a', area_ha: 0, is_forest_approved: true }],
          },
          {
            year: 2025,
            total_forest_approved_ha: 120,
            classes: [{ code: 88, name_es: 'Bosque templado', hex_color: '#329c5a', area_ha: 120, is_forest_approved: true }],
          },
        ];
        const html = renderToStaticMarkup(
          <ForestEvolutionChart
            series={zeroBaseSeries}
            legendClasses={MOCK_METADATA.legend_classes}
            selectedYear={2025}
          />
        );
        assertTrue(html.includes('No aplica / No disponible'), 'Expected safe fallback for zero baseline');
        assertTrue(html.includes('+120 ha'), 'Expected net positive change');
      },
    },
    {
      name: 'HU-VIS-12: ForestTransitionMatrix rejects inverted years and reports excluded nodata cleanly',
      fn: () => {
        const invalidHtml = renderToStaticMarkup(
          <ForestTransitionMatrix transitionStats={null} yearFrom={2025} yearTo={2010} />
        );
        assertTrue(invalidHtml.includes('Rango de años inválido'), 'Expected invalid range alert');

        const validTrans: TransitionStatsResponse = {
          region_id: '15110',
          region_name: 'Valle de Bravo',
          year_from: 2010,
          year_to: 2025,
          source: { key: 'mapbiomas_mexico' },
          valid_common_area_ha: 39800,
          excluded_nodata_ha: 25.4,
          changed_area_ha: 210,
          unchanged_area_ha: 39590,
          data_status: 'ready',
          transitions: [
            {
              class_from: 88,
              class_to: 24,
              name_from: 'Bosque templado',
              name_to: 'Área urbana',
              hex_from: '#329c5a',
              hex_to: '#d4271e',
              area_ha: 210,
              is_persistence: false,
            },
          ],
        };
        const readyHtml = renderToStaticMarkup(
          <ForestTransitionMatrix transitionStats={validTrans} yearFrom={2010} yearTo={2025} />
        );
        assertTrue(readyHtml.includes('Matriz de Transiciones de Uso del Suelo'), 'Expected transition matrix header');
        assertTrue(readyHtml.includes('Bosque templado'), 'Expected source class');
        assertTrue(readyHtml.includes('Área urbana'), 'Expected destination class');
      },
    },
    {
      name: 'HU-VIS-09 / HU-VIS-16 / RN-05 / RN-06: ForestStatsPanel & ForestLossChart isolate Hansen loss and show mandatory disclaimer',
      fn: () => {
        const lossReady: LossStatsResponse = {
          region_id: '15110',
          region_name: 'Valle de Bravo',
          indicator: 'gross_tree_cover_loss',
          unit: 'ha',
          source: { key: 'hansen_gfc', collection: 'v1.13' },
          canopy_threshold_pct: 30,
          total_period_loss_ha: 85.5,
          scientific_disclaimer:
            'La pérdida bruta de cobertura arbórea mide perturbaciones del dosel y NO equivale a deforestación permanente.',
          data_status: 'ready',
          series: [
            { year: 2010, gross_tree_cover_loss_ha: 35.0 },
            { year: 2025, gross_tree_cover_loss_ha: 50.5 },
          ],
        };
        const html = renderToStaticMarkup(
          <ForestStatsPanel
            selectedMunicipality={MOCK_MUNI}
            selectedYear={2025}
            activeIndicator="tree_cover_loss"
            annualStats={null}
            lossStats={lossReady}
            legendClasses={MOCK_METADATA.legend_classes}
            isExpanded={true}
            onOpenMetadataModal={() => {}}
          />
        );
        assertTrue(html.includes('Pérdida Bruta Arbórea (2025)'), 'Expected Hansen loss metric');
        assertTrue(html.includes('Hansen GFC v1.13'), 'Expected Hansen source badge');
        assertTrue(html.includes('≥ 30%'), 'Expected canopy threshold');
        assertTrue(html.includes('NO equivale'), 'Expected scientific disclaimer');
        assertTrue(!html.includes('Cobertura Forestal Aprobada'), 'Should not mix MapBiomas stock in Hansen view');

        const directChartHtml = renderToStaticMarkup(
          <ForestLossChart lossStats={lossReady} selectedYear={2025} />
        );
        assertTrue(directChartHtml.includes('Pérdida Bruta Anual de Dosel Arbóreo'), 'Expected loss chart header');
      },
    },
    {
      name: 'HU-VIS-19: ForestTransitionMatrix distinguishes HTTP 503 unavailable from pending_ingest',
      fn: () => {
        const unavailableTrans: TransitionStatsResponse = {
          region_id: '15110',
          region_name: 'Valle de Bravo',
          year_from: 2010,
          year_to: 2025,
          source: { key: 'mapbiomas_mexico' },
          transitions: [],
          data_status: 'unavailable',
        };
        const html = renderToStaticMarkup(
          <ForestTransitionMatrix
            transitionStats={unavailableTrans}
            yearFrom={2010}
            yearTo={2025}
            onRetry={() => {}}
          />
        );
        assertTrue(html.includes('no disponible temporalmente'), 'Expected unavailable message for transitions');
        assertTrue(html.includes('Reintentar consulta'), 'Expected retry button for transitions');
        assertTrue(!html.includes('pendiente de ingesta cruzada'), 'Should not mask 503 as pending_ingest');
      },
    },
    {
      name: 'RN-05 / DoD-01: ViewerSidebar isolates Hansen from MapBiomas change tools and guards single-year in compare mode',
      fn: () => {
        const htmlHansen = renderToStaticMarkup(
          <ViewerSidebar
            municipalities={[MOCK_MUNI]}
            selectedCode="15110"
            onSelectMunicipality={() => {}}
            activeIndicator="tree_cover_loss"
            onChangeIndicator={() => {}}
            isHansenReady={true}
            selectedYear={2025}
            onChangeYear={() => {}}
            isCompareMode={true}
            onToggleCompare={() => {}}
            compareYearA={2010}
            onChangeCompareYearA={() => {}}
            compareYearB={2025}
            onChangeCompareYearB={() => {}}
            isChangeHighlightActive={false}
            onToggleChangeHighlight={() => {}}
            annualStats={null}
            metadata={MOCK_METADATA}
            onOpenMetadataModal={() => {}}
            isOpenMobile={false}
            onCloseMobile={() => {}}
          />
        );
        assertTrue(!htmlHansen.includes('Resaltar zonas de cambio'), 'Should hide MapBiomas change highlight on Hansen');
        assertTrue(!htmlHansen.includes('Contrastes detectados'), 'Should hide MapBiomas contrasts on Hansen');
        assertTrue(htmlHansen.includes('Modo Comparativo activo'), 'Should explain single-year disable in compare mode');
      },
    },
  ];

  let passed = 0;
  let failed = 0;
  for (const tc of cases) {
    try {
      tc.fn();
      passed += 1;
      console.log(`  [PASS] ${tc.name}`);
    } catch (err) {
      failed += 1;
      console.error(`  [FAIL] ${tc.name}:`, err);
    }
  }

  return { total: cases.length, passed, failed };
}
