import { useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { initDatabase } from './db/dexie';

// Layouts
import { TechnicianLayout } from './layouts/TechnicianLayout';
import { AdminLayout } from './layouts/AdminLayout';

// Auth
import { LoginPage } from './features/auth/LoginPage';

// Technician Views
import { TechDashboard } from './features/technician/TechDashboard';
import { TechPlots } from './features/technician/TechPlots';
import { ParcelMapWorkspace } from './features/plots/ParcelMapWorkspace';
import { TechPlotDetail } from './features/technician/TechPlotDetail';
import { TechAuditWizard } from './features/technician/TechAuditWizard';
import { TechSyncCenter } from './features/technician/TechSyncCenter';
import { TechHistory } from './features/technician/TechHistory';
import { TechProfile } from './features/technician/TechProfile';

// Admin Views
import { AdminDashboard } from './features/admin/AdminDashboard';
import { AdminMap } from './features/admin/AdminMap';
import { AdminPlots } from './features/admin/AdminPlots';
import { AdminPlotDetail } from './features/admin/AdminPlotDetail';
import { AdminTriage } from './features/admin/AdminTriage';
import { AdminAudits } from './features/admin/AdminAudits';
import { AdminSubsidies } from './features/admin/AdminSubsidies';
import { AdminEvidence } from './features/admin/AdminEvidence';
import { AdminUsers } from './features/admin/AdminUsers';
import { AdminReports } from './features/admin/AdminReports';
import { AdminSystem } from './features/admin/AdminSystem';
import { ForestViewerPage } from './features/forest-viewer/pages/ForestViewerPage';
import { ProbosqueWorkspace } from './features/home/ProbosqueWorkspace';
import { GestionEstructuraPage } from './features/gestion/GestionEstructuraPage';
import { GuardaSesion } from './features/tramite/Cascaron';
import { BandejaDelegacion, EntradaRecepcion, PuertaCuentas } from './features/tramite/PuertaCuentas';
import { DetalleConvocatoria, FormularioConvocatoria, PaginaConvocatorias } from './features/tramite/Convocatorias';
import { FormularioSolicitud } from './features/tramite/Solicitudes';
import { VisitaTecnica } from './features/tramite/VisitaTecnica';
import { InformeVisita } from './features/tramite/InformeVisita';
import { AvisosSolicitante, ExpedienteSolicitante, NuevaCuenta, QuejaSolicitante, ResultadosConvocatoria } from './features/tramite/Pantallas';
import { BandejaComite, ExpedienteComite, ResultadosComite } from './features/tramite/Comite';
import { ListasTecnica, SesionComite } from './features/tramite/ListasVista';
import { BandejaAdhesion, SubirAdhesion } from './features/tramite/Adhesion';
import { BandejaSeguimiento, DatosPagoFinanzas, ExpedienteSeguimiento } from './features/tramite/Formalizacion';
import { PresupuestoFinanzas } from './features/tramite/Presupuesto';
import { BandejaEntregasFiduciaria, BandejaEntregasFinanzas, EntregaFiduciaria, EntregaFinanzas } from './features/tramite/Entregas';
import { BandejaArchivo, BandejaQuejas, Indicadores } from './features/tramite/Cierre';

export function App() {
  useEffect(() => {
    initDatabase();
  }, []);

  return (
    <AuthProvider>
      <BrowserRouter>
        <GuardaSesion />
        <Routes>
          {/* Public Forest Portal & Workspace */}
          <Route path="/" element={<ProbosqueWorkspace />} />
          <Route path="/visor" element={<ForestViewerPage />} />
          <Route path="/gestion" element={<GestionEstructuraPage />} />
          <Route path="/tramite" element={<PuertaCuentas />} />
          <Route path="/tramite/comite" element={<BandejaComite />} />
          <Route path="/tramite/comite/sesion" element={<SesionComite />} />
          <Route path="/tramite/comite/resultados" element={<ResultadosComite />} />
          <Route path="/tramite/listas" element={<ListasTecnica />} />
          <Route path="/tramite/adhesion" element={<BandejaAdhesion />} />
          <Route path="/tramite/adhesion/:id" element={<SubirAdhesion />} />
          <Route path="/tramite/comite/:id" element={<ExpedienteComite />} />
          <Route path="/tramite/finanzas" element={<Navigate to="/tramite/finanzas/pagos" replace />} />
          <Route path="/tramite/finanzas/pagos" element={<DatosPagoFinanzas />} />
          <Route path="/tramite/finanzas/presupuesto" element={<PresupuestoFinanzas />} />
          <Route path="/tramite/finanzas/entregas" element={<BandejaEntregasFinanzas />} />
          <Route path="/tramite/finanzas/entregas/:id" element={<EntregaFinanzas />} />
          <Route path="/tramite/finanzas/:id" element={<Navigate to="/tramite/finanzas/pagos" replace />} />
          <Route path="/tramite/fiduciaria" element={<BandejaEntregasFiduciaria />} />
          <Route path="/tramite/fiduciaria/:id" element={<EntregaFiduciaria />} />
          <Route path="/tramite/seguimiento" element={<BandejaSeguimiento />} />
          <Route path="/tramite/seguimiento/:id" element={<ExpedienteSeguimiento />} />
          <Route path="/tramite/bandeja" element={<BandejaDelegacion />} />
          <Route path="/tramite/recepcion" element={<EntradaRecepcion />} />
          <Route path="/tramite/solicitantes" element={<Navigate to="/tramite/bandeja" replace />} />
          <Route path="/tramite/convocatorias" element={<PaginaConvocatorias />} />
          <Route path="/tramite/expediente" element={<ExpedienteSolicitante />} />
          <Route path="/tramite/avisos" element={<AvisosSolicitante />} />
          <Route path="/tramite/queja" element={<QuejaSolicitante />} />
          <Route path="/tramite/quejas" element={<BandejaQuejas />} />
          <Route path="/tramite/archivo" element={<BandejaArchivo />} />
          <Route path="/tramite/indicadores" element={<Indicadores />} />
          <Route path="/tramite/resultados" element={<ResultadosConvocatoria />} />
          <Route path="/tramite/cuentas/nueva" element={<NuevaCuenta />} />
          <Route path="/tramite/convocatorias/nueva" element={<FormularioConvocatoria />} />
          <Route path="/tramite/convocatorias/:id/editar" element={<FormularioConvocatoria />} />
          <Route path="/tramite/convocatorias/:id" element={<DetalleConvocatoria />} />
          <Route path="/tramite/solicitudes/nueva" element={<FormularioSolicitud />} />
          <Route path="/tramite/solicitudes/:id" element={<FormularioSolicitud />} />
          <Route path="/tramite/solicitudes/:id/visita" element={<VisitaTecnica />} />
          <Route path="/tramite/solicitudes/:id/informe-visita" element={<InformeVisita />} />

          {/* Legacy Auth */}
          <Route path="/login" element={<LoginPage />} />

          {/* Technician Operational Workspace (/app) */}
          <Route path="/app" element={<TechnicianLayout />}>
            <Route index element={<TechDashboard />} />
            <Route path="plots" element={<TechPlots />} />
            <Route path="plots/new" element={<ParcelMapWorkspace />} />
            <Route path="plots/:id" element={<TechPlotDetail />} />
            <Route path="audit/:id" element={<TechAuditWizard />} />
            <Route path="sync" element={<TechSyncCenter />} />
            <Route path="history" element={<TechHistory />} />
            <Route path="profile" element={<TechProfile />} />
          </Route>

          {/* Admin Supervisory Workspace (/admin) */}
          <Route path="/admin" element={<AdminLayout />}>
            <Route index element={<AdminDashboard />} />
            <Route path="map" element={<AdminMap />} />
            <Route path="plots" element={<AdminPlots />} />
            <Route path="plots/:id" element={<AdminPlotDetail />} />
            <Route path="triage" element={<AdminTriage />} />
            <Route path="audits" element={<AdminAudits />} />
            <Route path="subsidies" element={<AdminSubsidies />} />
            <Route path="evidence" element={<AdminEvidence />} />
            <Route path="users" element={<AdminUsers />} />
            <Route path="reports" element={<AdminReports />} />
            <Route path="system" element={<AdminSystem />} />
          </Route>

          {/* Catch-all fallback */}
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
