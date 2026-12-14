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
import { ForestHistogramsView } from '../components/ForestHistogramsView';
import { ForestFiresView } from '../components/ForestFiresView';
import { InteractiveLegend } from '../components/InteractiveLegend';
import type {
  ActiveFiresResponse,
  AnnualStatsResponse,
  FireLossStatsResponse,
  FireWeatherResponse,
  ForestMetadata,
  LossStatsResponse,
  MunicipalChangeMapResponse,
  MunicipalFireSummaryResponse,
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
        assertTrue(!htmlHansen.includes('Diferencia de cambios'), 'Should hide MapBiomas change diff on Hansen');
        assertTrue(!htmlHansen.includes('Contrastes detectados'), 'Should hide MapBiomas contrasts on Hansen');
        assertTrue(htmlHansen.includes('Modo Comparativo activo'), 'Should explain single-year disable in compare mode');
      },
    },
    {
      name: 'HU-VIS-08: InteractiveLegend renders proportional composition bar, diff filters, and Hansen temporal histogram',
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
              year: 2010,
              total_forest_approved_ha: 33000,
              classes: [
                { code: 88, name_es: 'Bosque templado', hex_color: '#329c5a', area_ha: 33000, is_forest_approved: true, is_native_forest: true },
                { code: 24, name_es: 'Área urbana', hex_color: '#d4271e', area_ha: 7000, is_forest_approved: false, is_native_forest: false },
              ],
            },
            {
              year: 2025,
              total_forest_approved_ha: 32500,
              classes: [
                { code: 88, name_es: 'Bosque templado', hex_color: '#329c5a', area_ha: 32500, is_forest_approved: true, is_native_forest: true },
                { code: 24, name_es: 'Área urbana', hex_color: '#d4271e', area_ha: 7500, is_forest_approved: false, is_native_forest: false },
              ],
            },
          ],
        };

        const landCoverHtml = renderToStaticMarkup(
          <InteractiveLegend
            activeIndicator="land_cover"
            selectedYear={2025}
            onChangeYear={() => {}}
            isCompareMode={false}
            compareYearA={2010}
            compareYearB={2025}
            hasPixelTransitionRaster={false}
            changeDiffFilter="all"
            resolvedLegendItems={[{ code: 88, label: 'Bosque templado', color: '#329c5a' }]}
            legendClasses={MOCK_METADATA.legend_classes}
            legendSourceBadge="MapBiomas Col. 1.0"
            annualStats={stats}
            lossStats={null}
            transitionStats={null}
            selectedTerritoryName="Valle de Bravo"
          />
        );
        assertTrue(landCoverHtml.includes('Composición 2025'), 'Expected land cover interactive header');
        assertTrue(landCoverHtml.includes('Bosque templado'), 'Expected class row');
        assertTrue(landCoverHtml.includes('81.3%'), 'Expected proportional forest percentage');

        const diffHtml = renderToStaticMarkup(
          <InteractiveLegend
            activeIndicator="land_cover"
            selectedYear={2025}
            isCompareMode={false}
            compareYearA={2010}
            compareYearB={2025}
            hasPixelTransitionRaster={true}
            changeDiffFilter="loss"
            onChangeDiffFilter={() => {}}
            resolvedLegendItems={[
              { label: 'Pérdida de bosque', color: '#F59E0B' },
              { label: 'Recuperación forestal', color: '#00E5A0' },
            ]}
            legendClasses={MOCK_METADATA.legend_classes}
            legendSourceBadge="Cambios 2010→2025"
            annualStats={stats}
            lossStats={null}
            transitionStats={{
              region_id: '15110',
              region_name: 'Valle de Bravo',
              year_from: 2010,
              year_to: 2025,
              source: { key: 'mapbiomas_mexico' },
              changed_area_ha: 1200,
              unchanged_area_ha: 38800,
              data_status: 'ready',
              transitions: [
                {
                  class_from: 88,
                  class_to: 24,
                  name_from: 'Bosque templado',
                  name_to: 'Área urbana',
                  hex_from: '#329c5a',
                  hex_to: '#d4271e',
                  area_ha: 420,
                  is_persistence: false,
                },
              ],
            }}
            selectedTerritoryName="Valle de Bravo"
          />
        );
        assertTrue(diffHtml.includes('Cambios 2010→2025'), 'Expected diff header');
        assertTrue(diffHtml.includes('Principales flujos'), 'Expected top real transitions breakdown');

        const hansenHtml = renderToStaticMarkup(
          <InteractiveLegend
            activeIndicator="tree_cover_loss"
            selectedYear={2020}
            onChangeYear={() => {}}
            isCompareMode={false}
            compareYearA={2010}
            compareYearB={2025}
            hasPixelTransitionRaster={false}
            changeDiffFilter="all"
            resolvedLegendItems={[{ label: 'Pérdida temprana (2010–2014)', color: '#f59e0b' }]}
            legendClasses={MOCK_METADATA.legend_classes}
            legendSourceBadge="Hansen v1.13"
            annualStats={null}
            lossStats={{
              region_id: '15110',
              region_name: 'Valle de Bravo',
              indicator: 'gross_tree_cover_loss',
              unit: 'ha',
              source: { key: 'hansen_gfc' },
              canopy_threshold_pct: 30,
              scientific_disclaimer: 'No equivale a deforestación permanente.',
              data_status: 'ready',
              series: [
                { year: 2010, gross_tree_cover_loss_ha: 12.4 },
                { year: 2020, gross_tree_cover_loss_ha: 45.2 },
              ],
            }}
            transitionStats={null}
            selectedTerritoryName="Valle de Bravo"
          />
        );
        assertTrue(hansenHtml.includes('Clic en barra para saltar de año'), 'Expected interactive Hansen bar chart');
        assertTrue(hansenHtml.includes('Corte activo: ≤ 2020'), 'Expected active year cutoff indicator');
      },
    },
    {
      name: 'Histograms View: renders divergent advance/deterioration histogram, isolated Hansen loss histogram, and municipal frequency distribution',
      fn: () => {
        const headerWithTabs = renderToStaticMarkup(
          <ViewerHeader
            onToggleSidebarMobile={() => {}}
            onOpenMetadataModal={() => {}}
            selectedMuniName="Valle de Bravo"
            selectedMuniCode="15110"
            activeView="histograms"
            onChangeView={() => {}}
          />
        );
        assertTrue(headerWithTabs.includes('role="tablist"'), 'Expected view switcher tablist in header');
        assertTrue(headerWithTabs.includes('Histogramas'), 'Expected Histogramas tab label');

        const annualReady: AnnualStatsResponse = {
          region_id: '15110',
          region_name: 'Valle de Bravo',
          indicator: 'land_cover_area_by_class',
          unit: 'ha',
          source: { key: 'mapbiomas_mexico', collection: '1.0' },
          data_status: 'ready',
          series: [
            {
              year: 2010,
              total_forest_approved_ha: 32500,
              native_forest_ha: 32200,
              plantation_forest_ha: 300,
              nodata_area_ha: 5,
              valid_classified_ha: 40000,
              classes: [
                { code: 88, name_es: 'Bosque templado', hex_color: '#329c5a', area_ha: 32200, is_forest_approved: true, is_native_forest: true },
                { code: 9, name_es: 'Plantación forestal', hex_color: '#7a5900', area_ha: 300, is_forest_approved: true, is_native_forest: false },
              ],
            },
            {
              year: 2011,
              total_forest_approved_ha: 32320,
              native_forest_ha: 32020,
              plantation_forest_ha: 300,
              nodata_area_ha: 5,
              valid_classified_ha: 40000,
              classes: [
                { code: 88, name_es: 'Bosque templado', hex_color: '#329c5a', area_ha: 32020, is_forest_approved: true, is_native_forest: true },
                { code: 9, name_es: 'Plantación forestal', hex_color: '#7a5900', area_ha: 300, is_forest_approved: true, is_native_forest: false },
              ],
            },
            {
              year: 2012,
              total_forest_approved_ha: 32600,
              native_forest_ha: 32260,
              plantation_forest_ha: 340,
              nodata_area_ha: 4,
              valid_classified_ha: 40000,
              classes: [
                { code: 88, name_es: 'Bosque templado', hex_color: '#329c5a', area_ha: 32260, is_forest_approved: true, is_native_forest: true },
                { code: 9, name_es: 'Plantación forestal', hex_color: '#7a5900', area_ha: 340, is_forest_approved: true, is_native_forest: false },
              ],
            },
          ],
        };

        const lossReady: LossStatsResponse = {
          region_id: '15110',
          region_name: 'Valle de Bravo',
          indicator: 'gross_tree_cover_loss',
          unit: 'ha',
          source: { key: 'hansen_gfc', collection: 'v1.13' },
          canopy_threshold_pct: 30,
          total_period_loss_ha: 61.5,
          scientific_disclaimer:
            'La pérdida bruta de cobertura arbórea (Hansen) mide perturbaciones del dosel y NO equivale automáticamente a deforestación permanente.',
          data_status: 'ready',
          series: [
            { year: 2010, gross_tree_cover_loss_ha: 14.5 },
            { year: 2011, gross_tree_cover_loss_ha: 29.0 },
            { year: 2012, gross_tree_cover_loss_ha: 18.0 },
          ],
        };

        const municipalReady: MunicipalChangeMapResponse = {
          year_from: 2010,
          year_to: 2012,
          source: { key: 'mapbiomas_mexico', collection: '1.0' },
          data_status: 'ready',
          items: [
            {
              region_id: '15110',
              name: 'Valle de Bravo',
              forest_from_ha: 32500,
              forest_to_ha: 32600,
              delta_forest_ha: 100,
              nodata_ha: 5,
              change_category: 'gain',
            },
            {
              region_id: '15001',
              name: 'Acambay',
              forest_from_ha: 15000,
              forest_to_ha: 14720,
              delta_forest_ha: -280,
              nodata_ha: 2,
              change_category: 'loss',
            },
          ],
        };

        const readyHtml = renderToStaticMarkup(
          <ForestHistogramsView
            selectedMunicipality={MOCK_MUNI}
            municipalities={[MOCK_MUNI]}
            selectedYear={2012}
            rangeFrom={2010}
            rangeTo={2012}
            onChangeRange={() => {}}
            onSelectMunicipality={() => {}}
            onSelectYear={() => {}}
            onOpenYearOnMap={() => {}}
            onOpenMetadataModal={() => {}}
            onRetryStats={() => {}}
            annualStats={annualReady}
            lossStats={lossReady}
            municipalChanges={municipalReady}
            legendClasses={MOCK_METADATA.legend_classes}
            isLoadingStats={false}
          />
        );

        assertTrue(readyHtml.includes('Histograma de variación anual neta'), 'Expected divergent annual histogram title');
        assertTrue(readyHtml.includes('+100 ha'), 'Expected positive net period balance');
        assertTrue(readyHtml.includes('Histograma de superficie anual'), 'Expected annual stock histogram title');
        assertTrue(readyHtml.includes('Histograma de pérdida bruta anual de cobertura arbórea'), 'Expected isolated Hansen histogram');
        assertTrue(readyHtml.includes('NO equivale automáticamente'), 'Expected mandatory Hansen scientific disclaimer');
        assertTrue(readyHtml.includes('Distribución del cambio forestal en los 125 municipios'), 'Expected municipal frequency histogram');
        assertTrue(readyHtml.includes('Acambay'), 'Expected municipal deterioration item');

        const unavailableHtml = renderToStaticMarkup(
          <ForestHistogramsView
            selectedMunicipality={MOCK_MUNI}
            municipalities={[MOCK_MUNI]}
            selectedYear={2025}
            rangeFrom={2010}
            rangeTo={2025}
            onChangeRange={() => {}}
            onSelectMunicipality={() => {}}
            onSelectYear={() => {}}
            onOpenYearOnMap={() => {}}
            onOpenMetadataModal={() => {}}
            onRetryStats={() => {}}
            annualStats={{
              region_id: '15110',
              region_name: 'Valle de Bravo',
              indicator: 'land_cover_area_by_class',
              unit: 'ha',
              source: {},
              series: [],
              data_status: 'unavailable',
            }}
            lossStats={{
              region_id: '15110',
              region_name: 'Valle de Bravo',
              indicator: 'gross_tree_cover_loss',
              unit: 'ha',
              source: {},
              canopy_threshold_pct: 30,
              scientific_disclaimer: 'No equivale a deforestación permanente.',
              series: [],
              data_status: 'unavailable',
            }}
            municipalChanges={{
              year_from: 2010,
              year_to: 2025,
              source: {},
              items: [],
              data_status: 'unavailable',
            }}
            legendClasses={[]}
            isLoadingStats={false}
          />
        );

        assertTrue(
          unavailableHtml.includes('no disponible temporalmente'),
          'Expected honest HTTP 503 unavailable state in histograms view'
        );
        assertTrue(unavailableHtml.includes('Reintentar consulta'), 'Expected retry button in unavailable state');
      },
    },
    {
      name: 'Wildfires View: renders UMD/GLAD v1.13 fire loss series, NASA FIRMS hotspots, Open-Meteo telemetry, and honest unavailable state',
      fn: () => {
        const headerWithFires = renderToStaticMarkup(
          <ViewerHeader
            onToggleSidebarMobile={() => {}}
            onOpenMetadataModal={() => {}}
            selectedMuniName="Valle de Bravo"
            selectedMuniCode="15110"
            activeView="fires"
            onChangeView={() => {}}
          />
        );
        assertTrue(headerWithFires.includes('Incendios'), 'Expected Incendios tab label in header');

        const fireStatsReady: FireLossStatsResponse = {
          region_id: '15110',
          region_name: 'Valle de Bravo',
          indicator: 'tree_cover_loss_from_fires',
          unit: 'ha',
          source: { key: 'umd_fire_loss', collection: 'v1.13' },
          canopy_threshold_pct: 30,
          total_period_fire_loss_ha: 108.7,
          total_period_gross_loss_ha: 131.8,
          period_fire_share_pct: 82.5,
          peak_fire_year: 2024,
          peak_fire_loss_ha: 61.6,
          scientific_disclaimer:
            'La pérdida de cobertura arbórea por incendios (UMD/GLAD v1.13, Tyukavina et al., 2022) cuantifica perturbaciones del dosel cuyo agente directo fue el fuego.',
          data_status: 'ready',
          series: [
            { year: 2024, fire_loss_ha: 61.6, non_fire_loss_ha: 8.8, total_gross_loss_ha: 70.4, fire_share_pct: 87.5 },
            { year: 2025, fire_loss_ha: 47.1, non_fire_loss_ha: 14.3, total_gross_loss_ha: 61.4, fire_share_pct: 76.7 },
          ],
        };

        const municipalFiresReady: MunicipalFireSummaryResponse = {
          year_from: 2024,
          year_to: 2025,
          source: { key: 'umd_fire_loss' },
          total_state_fire_loss_ha: 1947.2,
          municipalities_with_fire_loss: 93,
          data_status: 'ready',
          items: [
            {
              region_id: '15110',
              name: 'Valle de Bravo',
              area_ha: 40059.9,
              fire_loss_ha: 108.7,
              total_gross_loss_ha: 131.8,
              fire_share_pct: 82.5,
              peak_year: 2024,
              peak_year_ha: 61.6,
              recent_year_ha: 47.1,
              pressure_category: 'high',
            },
            {
              region_id: '15077',
              name: 'San Simón de Guerrero',
              area_ha: 13081.2,
              fire_loss_ha: 215.4,
              total_gross_loss_ha: 310.0,
              fire_share_pct: 69.5,
              peak_year: 2024,
              peak_year_ha: 145.0,
              recent_year_ha: 70.4,
              pressure_category: 'very_high',
            },
          ],
        };

        const activeFiresReady: ActiveFiresResponse = {
          window: '7d',
          region_id: '15110',
          region_name: 'Valle de Bravo',
          fetched_at: '2026-12-14T16:00:00Z',
          source: { key: 'nasa_firms' },
          scientific_disclaimer:
            'Un punto de calor satelital (NASA FIRMS) detecta radiación infrarroja activa y requiere verificación en campo.',
          state_total_hotspots: 12,
          region_hotspots_count: 1,
          high_confidence_count: 1,
          affected_municipalities_count: 6,
          max_frp_mw: 18.6,
          total_frp_mw: 18.6,
          by_sensor: { 'VIIRS 375m (NOAA-20)': 1 },
          by_date: [
            { date: '2026-12-10', count: 1, total_frp_mw: 9.2 },
            { date: '2026-12-11', count: 1, total_frp_mw: 18.6 },
          ],
          by_municipality: [
            { region_id: '15110', municipality_name: 'Valle de Bravo', count: 1, max_frp_mw: 18.6 },
          ],
          hotspots: [
            {
              id: 'n20-1',
              latitude: 19.1885,
              longitude: -100.1045,
              region_id: '15110',
              municipality_name: 'Valle de Bravo',
              acq_date: '2026-12-11',
              acq_time_utc: '19:45 UTC',
              daynight: 'D',
              satellite: 'NOAA-20',
              sensor: 'VIIRS 375m (NOAA-20)',
              confidence: 'high',
              frp_mw: 18.6,
              brightness_k: 342.4,
            },
          ],
          data_status: 'ready',
        };

        const weatherReady: FireWeatherResponse = {
          region_id: '15110',
          region_name: 'Valle de Bravo',
          latitude: 19.19,
          longitude: -100.13,
          temperature_c: 24.5,
          relative_humidity_pct: 23.0,
          wind_speed_kmh: 19.2,
          vapour_pressure_deficit_kpa: 2.3,
          precip_last_7d_mm: 0.0,
          propensity_level: 'high',
          propensity_score: 68,
          propensity_note: 'Condiciones secas con propensión elevada de propagación.',
          source: { key: 'open_meteo' },
          data_status: 'ready',
        };

        const mockGeo: GeoJSON.FeatureCollection = {
          type: 'FeatureCollection',
          features: [
            {
              type: 'Feature',
              properties: { inegi_code: '15110', name: 'Valle de Bravo' },
              geometry: {
                type: 'Polygon',
                coordinates: [
                  [
                    [-100.25, 19.1],
                    [-99.95, 19.1],
                    [-99.95, 19.3],
                    [-100.25, 19.3],
                    [-100.25, 19.1],
                  ],
                ],
              },
            },
          ],
        };

        const firesHtml = renderToStaticMarkup(
          <ForestFiresView
            selectedMunicipality={MOCK_MUNI}
            municipalities={[MOCK_MUNI]}
            municipalitiesGeoJSON={mockGeo}
            stateGeoJSON={mockGeo}
            fireMap={<div>Mapa principal con capa de incendios</div>}
            selectedYear={2025}
            rangeFrom={2024}
            rangeTo={2025}
            activeWindow="7d"
            onChangeRange={() => {}}
            onChangeActiveWindow={() => {}}
            onSelectMunicipality={() => {}}
            onSelectYear={() => {}}
            onOpenYearOnMap={() => {}}
            onOpenMetadataModal={() => {}}
            onRetryFireData={() => {}}
            fireLossStats={fireStatsReady}
            fireRasterLayer={{
              id: 'umd_fire_loss_2025',
              indicator: 'fire_loss',
              name: 'Pérdida arbórea por incendios 2025',
              year: 2025,
              tile_strategy: 'local_xyz',
              tile_url_template: '/api/v1/forest/tiles/fire-loss/2025/{z}/{x}/{y}.png',
              status: 'ready',
              legend: [{ label: 'Incendio forestal reciente (2020–2025)', color: '#dc2626' }],
            }}
            municipalFireSummary={municipalFiresReady}
            activeFires={activeFiresReady}
            fireWeather={weatherReady}
            annualStats={null}
            isLoadingFires={false}
          />
        );

        assertTrue(firesHtml.includes('Monitoreo satelital de incendios forestales'), 'Expected wildfires header');
        assertTrue(firesHtml.includes('108.7 ha'), 'Expected accumulated fire-driven canopy loss');
        assertTrue(firesHtml.includes('/api/v1/forest/fires/overlay.png?'), 'Expected exact burned-zones PNG overlay in SVG map');
        assertTrue(firesHtml.includes('Zonas exactas (30 m)'), 'Expected exact burned-zones toggle button');
        assertTrue(firesHtml.includes('18.6 MW'), 'Expected NASA FIRMS FRP telemetry');
        assertTrue(firesHtml.includes('VIIRS 375m (NOAA-20)'), 'Expected VIIRS sensor attribution');
        assertTrue(firesHtml.includes('San Simón de Guerrero'), 'Expected priority municipal fire ranking item');
        assertTrue(firesHtml.includes('Tyukavina'), 'Expected UMD/GLAD scientific citation');
        assertTrue(firesHtml.includes('verificación en campo'), 'Expected NASA FIRMS scientific disclaimer');

        const fireLegendHtml = renderToStaticMarkup(
          <InteractiveLegend
            activeIndicator="fire_loss"
            selectedYear={2025}
            onChangeYear={() => {}}
            isCompareMode={false}
            compareYearA={2010}
            compareYearB={2025}
            hasPixelTransitionRaster={false}
            changeDiffFilter="all"
            resolvedLegendItems={[{ label: 'Incendio forestal reciente (2020–2025)', color: '#dc2626' }]}
            legendClasses={MOCK_METADATA.legend_classes}
            legendSourceBadge="UMD Incendios v1.13"
            annualStats={null}
            lossStats={null}
            fireLossStats={fireStatsReady}
            transitionStats={null}
            selectedTerritoryName="Valle de Bravo"
          />
        );
        assertTrue(fireLegendHtml.includes('Zonas incendiadas (2025)'), 'Expected fire_loss legend header');
        assertTrue(fireLegendHtml.includes('61.6'), 'Expected fire_loss annual bar value in interactive legend');

        const firePanelHtml = renderToStaticMarkup(
          <ForestStatsPanel
            selectedMunicipality={MOCK_MUNI}
            selectedYear={2025}
            activeIndicator="fire_loss"
            annualStats={null}
            lossStats={null}
            fireLossStats={fireStatsReady}
            legendClasses={MOCK_METADATA.legend_classes}
            isExpanded={true}
            onOpenMetadataModal={() => {}}
          />
        );
        assertTrue(firePanelHtml.includes('Pérdida por Incendios (2025)'), 'Expected fire_loss expanded stats metric');
        assertTrue(firePanelHtml.includes('UMD/GLAD Fires v1.13'), 'Expected UMD/GLAD Fires source badge');

        const firesUnavailableHtml = renderToStaticMarkup(
          <ForestFiresView
            selectedMunicipality={MOCK_MUNI}
            municipalities={[MOCK_MUNI]}
            municipalitiesGeoJSON={null}
            stateGeoJSON={null}
            selectedYear={2025}
            rangeFrom={2010}
            rangeTo={2025}
            activeWindow="7d"
            onChangeRange={() => {}}
            onChangeActiveWindow={() => {}}
            onSelectMunicipality={() => {}}
            onSelectYear={() => {}}
            onOpenYearOnMap={() => {}}
            onOpenMetadataModal={() => {}}
            onRetryFireData={() => {}}
            fireLossStats={{
              region_id: '15110',
              region_name: 'Valle de Bravo',
              indicator: 'tree_cover_loss_from_fires',
              unit: 'ha',
              source: {},
              canopy_threshold_pct: 30,
              scientific_disclaimer: 'Disclaimer',
              series: [],
              data_status: 'unavailable',
            }}
            municipalFireSummary={null}
            activeFires={null}
            fireWeather={null}
            annualStats={null}
            isLoadingFires={false}
          />
        );
        assertTrue(
          firesUnavailableHtml.includes('no disponible temporalmente'),
          'Expected honest unavailable state for fire loss stats'
        );
        assertTrue(firesUnavailableHtml.includes('Reintentar consulta'), 'Expected retry button on fire outage');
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
