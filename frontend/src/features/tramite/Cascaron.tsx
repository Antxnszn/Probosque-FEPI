import { useEffect, type ReactNode } from 'react';
import { Link, Navigate, useLocation } from 'react-router-dom';
import { RUTA_PUBLICA, irAConvocatoriasPublicas, leerCuenta, tokenVencido, type CuentaTramite } from './cliente';
import './tramite.css';

export const titulo = '';
export const accion = 'btn btn-primary';
export const secundario = 'btn btn-outline';
export const campo = 'campo';
export const tarjeta = 'card';

function Bosque() {
  return (
    <svg className="header-forest" viewBox="0 0 560 90" preserveAspectRatio="none" aria-hidden="true">
      <path d="M0 90 L80 65 L157 77 L230 35 L305 70 L390 26 L475 60 L560 4 L560 90Z" fill="#e4f1e7" />
      <path d="M0 90 L130 78 L210 86 L285 66 L365 84 L435 53 L560 56 L560 90Z" fill="#b6d8c2" opacity=".75" />
      <g fill="#528e61" opacity=".82">
        <path d="m447 76 17-49 17 49-8-6 0 20-18 0 0-20z" />
        <path d="m485 76 16-55 17 55-8-7 0 21-17 0 0-21z" />
        <path d="m524 74 16-66 20 66-10-7 0 23-18 0 0-23z" />
      </g>
      <g fill="#2d7048">
        <path d="m481 87 24-50 24 50-13-10v13h-23V77z" />
        <path d="m520 82 23-70 24 70-13-12v20h-22V70z" />
      </g>
    </svg>
  );
}

function menuDe(cuenta: CuentaTramite | null, ruta: string) {
  if (!cuenta) return [];
  if (cuenta.clase === 'solicitante') {
    return [
      { id: 'inicio', nombre: 'Inicio', to: '/tramite' },
      { id: 'convocatorias', nombre: 'Convocatorias', to: '/tramite/convocatorias' },
      { id: 'expediente', nombre: 'Expediente', to: '/tramite/expediente' },
      { id: 'avisos', nombre: 'Avisos', to: '/tramite/avisos' },
      { id: 'queja', nombre: 'Queja', to: '/tramite/queja' },
    ];
  }
  if (cuenta.puesto === 'convocatorias') {
    return [
      { id: 'inicio', nombre: 'Inicio', to: '/tramite' },
      { id: 'convocatorias', nombre: 'Convocatorias', to: '/tramite/convocatorias' },
      { id: 'nueva', nombre: 'Nueva', to: '/tramite/convocatorias/nueva' },
      { id: 'resultados', nombre: 'Resultados', to: '/tramite/resultados' },
    ];
  }
  if (cuenta.puesto === 'super_admin') {
    return [
      { id: 'inicio', nombre: 'Cuentas', to: '/tramite' },
      { id: 'nueva', nombre: 'Nueva cuenta', to: '/tramite/cuentas/nueva' },
    ];
  }
  if (cuenta.puesto === 'comite') return [
    { id: 'inicio', nombre: 'Inicio', to: '/tramite' },
    { id: 'bandeja', nombre: 'Bandeja', to: '/tramite/comite' },
    { id: 'resultados', nombre: 'Resultados', to: '/tramite/comite/resultados' },
  ];
  if (cuenta.puesto === 'delegacion') {
    return [
      { id: 'inicio', nombre: 'Inicio', to: '/tramite' },
      { id: 'bandeja', nombre: 'Bandeja', to: '/tramite/bandeja' },
      { id: 'recepcion', nombre: 'Recepción', to: ruta.startsWith('/tramite/solicitudes/') ? ruta : '/tramite/recepcion' },
    ];
  }
  if (cuenta.puesto === 'unidad_juridica' || cuenta.puesto === 'area_tecnica') {
    return [
      { id: 'inicio', nombre: 'Inicio', to: '/tramite' },
      { id: 'bandeja', nombre: 'Bandeja', to: '/tramite/bandeja' },
      ...(ruta.startsWith('/tramite/solicitudes/') ? [{ id: 'dictamen', nombre: 'Dictamen', to: ruta }] : []),
    ];
  }
  return [{ id: 'inicio', nombre: 'Inicio', to: '/tramite' }];
}

function activoDe(ruta: string, cuenta: CuentaTramite | null) {
  if (cuenta?.puesto === 'comite') return ruta.startsWith('/tramite/comite/resultados') ? 'resultados' : ruta.startsWith('/tramite/comite') ? 'bandeja' : 'inicio';
  if (cuenta?.puesto === 'unidad_juridica' || cuenta?.puesto === 'area_tecnica') {
    if (ruta.startsWith('/tramite/solicitudes')) return 'dictamen';
    if (ruta.startsWith('/tramite/bandeja')) return 'bandeja';
    return 'inicio';
  }
  if (cuenta?.puesto === 'delegacion') {
    if (ruta.startsWith('/tramite/bandeja') || ruta.startsWith('/tramite/solicitantes')) return 'bandeja';
    if (ruta.startsWith('/tramite/recepcion') || ruta.startsWith('/tramite/solicitudes')) return 'recepcion';
    return 'inicio';
  }
  if (ruta.startsWith('/tramite/solicitudes')) return 'convocatorias';
  if (ruta.startsWith('/tramite/convocatorias/nueva') || ruta.endsWith('/editar')) return 'nueva';
  if (ruta.startsWith('/tramite/convocatorias')) return 'convocatorias';
  if (ruta.startsWith('/tramite/expediente')) return 'expediente';
  if (ruta.startsWith('/tramite/avisos')) return 'avisos';
  if (ruta.startsWith('/tramite/queja')) return 'queja';
  if (ruta.startsWith('/tramite/resultados')) return 'resultados';
  if (ruta.startsWith('/tramite/cuentas/nueva')) return 'nueva';
  return 'inicio';
}

function rolDe(cuenta: CuentaTramite) {
  if (cuenta.clase === 'solicitante') return 'Solicitante del apoyo';
  if (cuenta.puesto === 'super_admin') return 'Crea las cuentas del personal';
  if (cuenta.puesto === 'convocatorias') return 'Publicación de convocatorias';
  if (cuenta.puesto === 'delegacion') return `Recibe solicitudes en ${cuenta.delegacion || 'su delegación'}`;
  if (cuenta.puesto === 'coordinacion_delegaciones') return 'Coordina a las delegaciones';
  if (cuenta.puesto === 'unidad_juridica') return 'Dictamina en lo jurídico';
  if (cuenta.puesto === 'area_tecnica') return 'Dictamina en lo técnico';
  if (cuenta.puesto === 'comite') return 'Comité de Admisión y Seguimiento';
  if (cuenta.puesto === 'administracion_finanzas') return 'Registra la entrega del apoyo';
  if (cuenta.puesto === 'seguimiento') return 'Da seguimiento al apoyo';
  if (cuenta.puesto === 'gestion_documental') return 'Archiva los expedientes';
  if (cuenta.puesto === 'uippe') return 'Consulta los indicadores';
  if (cuenta.puesto === 'fiduciaria') return 'Registra el pago del fideicomiso';
  if (cuenta.puesto === 'organo_control') return 'Atiende las quejas';
  return 'Personal de PROBOSQUE';
}

function Chip({ cuenta }: { cuenta: CuentaTramite | null }) {
  if (!cuenta) return <div className="document-chip">Trámite de apoyos 2026</div>;
  const rol = rolDe(cuenta);
  return (
    <div className="document-chip" title={`${cuenta.nombre}. ${rol}`}>
      <strong>{cuenta.nombre}</strong>
      <small>{rol}</small>
    </div>
  );
}

export function GuardaSesion() {
  const ruta = useLocation().pathname;
  const vencido = tokenVencido();
  useEffect(() => {
    if (vencido) irAConvocatoriasPublicas();
  }, [vencido]);
  if (!vencido || ruta === RUTA_PUBLICA) return null;
  return <Navigate to={RUTA_PUBLICA} replace />;
}

export function Cascaron({ children, publico = false }: { children: ReactNode; chip?: string; publico?: boolean }) {
  const cuenta = leerCuenta();
  const ruta = useLocation().pathname;

  const marca = (
    <header className="topbar">
      <div className="state-logo"><div className="crest" aria-hidden="true">✥</div><span>GOBIERNO DEL<br />ESTADO DE MÉXICO</span></div>
      <div className="topbar-divider" />
      <Link to={cuenta ? '/tramite' : RUTA_PUBLICA} className="probosque">PROB<span className="brand-o">◉</span>SQUE<small>Estado de México</small></Link>
      <Chip cuenta={publico ? null : cuenta} />
      <Bosque />
    </header>
  );

  if (publico || !cuenta) {
    return <div className="pb">{marca}<main className="publico">{children}</main></div>;
  }

  const activo = activoDe(ruta, cuenta);
  return (
    <div className="pb">
      {marca}
      <div className="app">
        <aside>
          <div className="sidebar-brand">
            <div className="sidebar-logo" aria-hidden="true">♣</div>
            <div><strong>{cuenta.nombre}</strong><small>{rolDe(cuenta)}</small></div>
          </div>
          <nav>
            {menuDe(cuenta, ruta).map((item) => (
              <Link key={item.id} className={item.id === activo ? 'navlink active' : 'navlink'} to={item.to}>{item.nombre}</Link>
            ))}
            <button
              type="button"
              className="navlink"
              onClick={() => irAConvocatoriasPublicas()}
            >
              Salir
            </button>
          </nav>
        </aside>
        <main>{children}</main>
      </div>
    </div>
  );
}
