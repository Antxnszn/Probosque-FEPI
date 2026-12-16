import { useEffect, useState, type ReactNode } from 'react';
import { Link, Navigate, useLocation } from 'react-router-dom';
import { PROGRAMAS, RUTA_PUBLICA, irAConvocatoriasPublicas, leerCuenta, tokenVencido, type CuentaTramite } from './cliente';
import { marcasMenu } from './notificaciones';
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
  if (cuenta.puesto === 'administracion_finanzas') return [
    { id: 'inicio', nombre: 'Inicio', to: '/tramite' },
    { id: 'contratos', nombre: 'Contratos', to: '/tramite/finanzas' },
    { id: 'presupuesto', nombre: 'Presupuesto', to: '/tramite/finanzas/presupuesto' },
    { id: 'pagos', nombre: 'Datos de pago', to: '/tramite/finanzas/pagos' },
    { id: 'pedidos', nombre: 'Pedidos de pago', to: '/tramite/finanzas/pedidos' },
    { id: 'reintegros', nombre: 'Reintegros', to: '/tramite/finanzas/reintegros' },
  ];
  if (cuenta.puesto === 'fiduciaria') return [
    { id: 'inicio', nombre: 'Inicio', to: '/tramite' },
    { id: 'pedidos', nombre: 'Pedidos de cheque', to: '/tramite/fiduciaria' },
    { id: 'reintegros', nombre: 'Reintegros', to: '/tramite/fiduciaria/reintegros' },
  ];
  if (cuenta.puesto === 'seguimiento') return [
    { id: 'inicio', nombre: 'Inicio', to: '/tramite' },
    { id: 'expedientes', nombre: 'Expedientes', to: '/tramite/seguimiento' },
    { id: 'archivo', nombre: 'Archivo', to: '/tramite/seguimiento/archivo' },
  ];
  if (cuenta.puesto === 'gestion_documental') return [
    { id: 'inicio', nombre: 'Inicio', to: '/tramite' },
    { id: 'expedientes', nombre: 'Expedientes', to: '/tramite/archivo' },
  ];
  if (cuenta.puesto === 'uippe') return [
    { id: 'inicio', nombre: 'Inicio', to: '/tramite' },
    { id: 'expedientes', nombre: 'Expedientes', to: '/tramite/archivo' },
    { id: 'indicadores', nombre: 'Indicadores', to: '/tramite/indicadores' },
  ];
  if (cuenta.puesto === 'organo_control') return [
    { id: 'inicio', nombre: 'Inicio', to: '/tramite' },
    { id: 'quejas', nombre: 'Quejas', to: '/tramite/quejas' },
  ];
  if (cuenta.puesto === 'comite') return [
    { id: 'inicio', nombre: 'Inicio', to: '/tramite' },
    { id: 'bandeja', nombre: 'Bandeja', to: '/tramite/comite' },
    { id: 'sesion', nombre: 'Sesión', to: '/tramite/comite/sesion' },
    { id: 'resultados', nombre: 'Publicación', to: '/tramite/comite/resultados' },
    { id: 'reintegros', nombre: 'Reintegros', to: '/tramite/comite/reintegros' },
  ];
  if (cuenta.puesto === 'delegacion') {
    return [
      { id: 'inicio', nombre: 'Inicio', to: '/tramite' },
      { id: 'bandeja', nombre: 'Bandeja', to: '/tramite/bandeja' },
      { id: 'recepcion', nombre: 'Recepción', to: ruta.startsWith('/tramite/solicitudes/') ? ruta : '/tramite/recepcion' },
      { id: 'pedidos', nombre: 'Pedidos de pago', to: '/tramite/pedidos' },
      { id: 'periodo', nombre: 'Seguimiento', to: '/tramite/periodo' },
    ];
  }
  if (cuenta.puesto === 'area_tecnica') {
    return [
      { id: 'inicio', nombre: 'Inicio', to: '/tramite' },
      { id: 'bandeja', nombre: 'Bandeja', to: '/tramite/bandeja' },
      { id: 'listas', nombre: 'Listas', to: '/tramite/listas' },
      { id: 'adhesion', nombre: 'Adhesión', to: '/tramite/adhesion' },
      { id: 'pedidos', nombre: 'Pedidos de pago', to: '/tramite/pedidos' },
      ...(ruta.startsWith('/tramite/solicitudes/') ? [{ id: 'dictamen', nombre: 'Dictamen', to: ruta }] : []),
    ];
  }
  if (cuenta.puesto === 'unidad_juridica') {
    return [
      { id: 'inicio', nombre: 'Inicio', to: '/tramite' },
      { id: 'bandeja', nombre: 'Bandeja', to: '/tramite/bandeja' },
      { id: 'reintegros', nombre: 'Reintegros', to: '/tramite/juridica/reintegros' },
      ...(ruta.startsWith('/tramite/solicitudes/') ? [{ id: 'dictamen', nombre: 'Dictamen', to: ruta }] : []),
    ];
  }
  return [{ id: 'inicio', nombre: 'Inicio', to: '/tramite' }];
}

function activoDe(ruta: string, cuenta: CuentaTramite | null) {
  if (cuenta?.puesto === 'administracion_finanzas') {
    if (ruta.startsWith('/tramite/finanzas/reintegros')) return 'reintegros';
    if (ruta.startsWith('/tramite/finanzas/presupuesto')) return 'presupuesto';
    if (ruta.startsWith('/tramite/finanzas/pedidos') || ruta.startsWith('/tramite/finanzas/entregas')) return 'pedidos';
    if (ruta.startsWith('/tramite/finanzas/pagos')) return 'pagos';
    if (ruta === '/tramite/finanzas' || /^\/tramite\/finanzas\/\d+/.test(ruta)) return 'contratos';
    return 'inicio';
  }
  if (cuenta?.puesto === 'fiduciaria') {
    if (ruta.startsWith('/tramite/fiduciaria/reintegros')) return 'reintegros';
    return ruta.startsWith('/tramite/fiduciaria') ? 'pedidos' : 'inicio';
  }
  if (cuenta?.puesto === 'seguimiento') {
    if (ruta.startsWith('/tramite/seguimiento/archivo')) return 'archivo';
    return ruta.startsWith('/tramite/seguimiento') ? 'expedientes' : 'inicio';
  }
  if (cuenta?.puesto === 'gestion_documental') return ruta.startsWith('/tramite/archivo') ? 'expedientes' : 'inicio';
  if (cuenta?.puesto === 'uippe') {
    if (ruta.startsWith('/tramite/indicadores')) return 'indicadores';
    return ruta.startsWith('/tramite/archivo') ? 'expedientes' : 'inicio';
  }
  if (cuenta?.puesto === 'organo_control') return ruta.startsWith('/tramite/quejas') ? 'quejas' : 'inicio';
  if (cuenta?.puesto === 'comite') {
    if (ruta.startsWith('/tramite/comite/reintegros')) return 'reintegros';
    if (ruta.startsWith('/tramite/comite/resultados')) return 'resultados';
    if (ruta.startsWith('/tramite/comite/sesion')) return 'sesion';
    return ruta.startsWith('/tramite/comite') ? 'bandeja' : 'inicio';
  }
  if (cuenta?.puesto === 'area_tecnica') {
    if (ruta.startsWith('/tramite/pedidos')) return 'pedidos';
    if (ruta.startsWith('/tramite/adhesion')) return 'adhesion';
    if (ruta.startsWith('/tramite/listas')) return 'listas';
    if (ruta.startsWith('/tramite/solicitudes')) return 'dictamen';
    if (ruta.startsWith('/tramite/bandeja')) return 'bandeja';
    return 'inicio';
  }
  if (cuenta?.puesto === 'unidad_juridica') {
    if (ruta.startsWith('/tramite/juridica/reintegros')) return 'reintegros';
    if (ruta.startsWith('/tramite/solicitudes')) return 'dictamen';
    if (ruta.startsWith('/tramite/bandeja')) return 'bandeja';
    return 'inicio';
  }
  if (cuenta?.puesto === 'delegacion') {
    if (ruta.startsWith('/tramite/periodo')) return 'periodo';
    if (ruta.startsWith('/tramite/pedidos')) return 'pedidos';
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
  if (cuenta.puesto === 'administracion_finanzas') return 'Consulta los datos de pago';
  if (cuenta.puesto === 'seguimiento') return 'Da seguimiento al apoyo';
  if (cuenta.puesto === 'gestion_documental') return 'Archiva los expedientes';
  if (cuenta.puesto === 'uippe') return 'Consulta los indicadores';
  if (cuenta.puesto === 'fiduciaria') return 'Registra el pago del fideicomiso';
  if (cuenta.puesto === 'organo_control') return 'Atiende las quejas';
  return 'Personal de PROBOSQUE';
}

function Chip({ cuenta, programa }: { cuenta: CuentaTramite | null; programa?: string }) {
  if (!cuenta) return <div className="document-chip">Trámite de apoyos 2026</div>;
  const rol = rolDe(cuenta);
  return (
    <div className="document-chip" title={[cuenta.nombre, rol, programa].filter(Boolean).join('. ')}>
      <strong>{cuenta.nombre}</strong>
      <small>{rol}</small>
      {programa ? <small>{programa}</small> : null}
    </div>
  );
}

export function GuardaSesion() {
  const ruta = useLocation().pathname;
  const esRutaTramite = ruta === '/tramite' || ruta.startsWith('/tramite/');
  const vencido = esRutaTramite && tokenVencido();
  useEffect(() => {
    if (vencido) irAConvocatoriasPublicas();
  }, [vencido]);
  if (!esRutaTramite || !vencido || ruta === RUTA_PUBLICA) return null;
  return <Navigate to={RUTA_PUBLICA} replace />;
}

function usarPuntos(cuenta: CuentaTramite | null, ruta: string) {
  const [puntos, setPuntos] = useState<Record<string, boolean>>({});
  const activo = activoDe(ruta, cuenta);
  const cuentaId = cuenta?.id;
  useEffect(() => {
    const actual = leerCuenta();
    if (!actual || actual.id !== cuentaId) return undefined;
    let vigente = true;
    const revisar = () => {
      const sesion = leerCuenta();
      if (!sesion || sesion.id !== cuentaId) return;
      marcasMenu(sesion, activo).then((marcas) => {
        if (!vigente) return;
        setPuntos((previo) => {
          const claves = Object.keys(marcas);
          const igual = claves.length === Object.keys(previo).length && claves.every((clave) => previo[clave] === marcas[clave]);
          return igual ? previo : marcas;
        });
      }).catch(() => undefined);
    };
    revisar();
    const reloj = window.setInterval(revisar, 20000);
    window.addEventListener('focus', revisar);
    return () => {
      vigente = false;
      window.clearInterval(reloj);
      window.removeEventListener('focus', revisar);
    };
  }, [cuentaId, activo]);
  return puntos;
}

export function Cascaron({ children, publico = false, programa }: { children: ReactNode; chip?: string; publico?: boolean; programa?: string }) {
  const cuenta = leerCuenta();
  const nombrePrograma = programa ? PROGRAMAS[programa] : undefined;
  const ruta = useLocation().pathname;
  const puntos = usarPuntos(publico ? null : cuenta, ruta);

  const marca = (
    <header className="topbar">
      <Link to="/" className="state-logo" title="Ir al inicio"><div className="crest" aria-hidden="true">✥</div><span>GOBIERNO DEL<br />ESTADO DE MÉXICO</span></Link>
      <div className="topbar-divider" />
      <Link to={cuenta ? '/tramite' : RUTA_PUBLICA} className="probosque">PROB<span className="brand-o">◉</span>SQUE<small>Estado de México</small></Link>
      <Chip cuenta={publico ? null : cuenta} programa={nombrePrograma} />
      <nav className="topbar-nav" aria-label="Navegación general">
        <Link to="/" className="topbar-nav-link">Inicio</Link>
        <Link to="/visor" className="topbar-nav-link">Visor Forestal</Link>
      </nav>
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
            <div><strong>{cuenta.nombre}</strong><small>{rolDe(cuenta)}</small>{nombrePrograma ? <small className="sidebar-programa">{nombrePrograma}</small> : null}</div>
          </div>
          <nav>
            {menuDe(cuenta, ruta).map((item) => (
              <Link key={item.id} className={item.id === activo ? 'navlink active' : 'navlink'} to={item.to} aria-current={item.id === activo ? 'page' : undefined}>
                {item.nombre}
                {puntos[item.id] ? <span className="nav-punto" aria-label="Hay algo nuevo" /> : null}
              </Link>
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
