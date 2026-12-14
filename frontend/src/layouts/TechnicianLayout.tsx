import { useState, useEffect } from 'react';
import { Link, NavLink, Outlet } from 'react-router-dom';
import {
  Trees,
  Layers,
  Send,
  History,
  User,
  WifiOff,
  HardDrive,
  Crosshair,
  ArrowRightLeft,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { checkAndRequestStorageHealth, formatBytes } from '../services/storage';
import type { StorageHealthInfo } from '../services/storage';
import { getCurrentGPSPosition } from '../services/gps';
import type { GPSPosition } from '../services/gps';
import { db } from '../db/dexie';
import { InstitucionalHeader } from '../components/layout/InstitucionalHeader';

export function TechnicianLayout() {
  const { isOnline, switchRole } = useAuth();
  const [storageInfo, setStorageInfo] = useState<StorageHealthInfo | null>(null);
  const [currentGps, setCurrentGps] = useState<GPSPosition | null>(null);
  const [gpsLoading, setGpsLoading] = useState(false);
  const [pendingCount, setPendingCount] = useState(0);

  useEffect(() => {
    async function loadStatus() {
      const s = await checkAndRequestStorageHealth();
      setStorageInfo(s);

      const pAudits = await db.audits.where('syncStatus').equals('PENDING').count();
      const pEvidence = await db.evidence.where('syncStatus').equals('PENDING').count();
      setPendingCount(pAudits + pEvidence);
    }
    loadStatus();
    const interval = setInterval(loadStatus, 4000);
    return () => clearInterval(interval);
  }, []);

  async function handleRefreshGPS() {
    setGpsLoading(true);
    try {
      const pos = await getCurrentGPSPosition();
      setCurrentGps(pos);
    } catch (e: unknown) {
      console.warn('GPS error:', e);
    } finally {
      setGpsLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#F4F8F9] text-[#111827] flex flex-col font-sans pb-24">
      <InstitucionalHeader
        chipTitle="PROBOSQUE Campo"
        chipSubtitle="Operación in situ y muestreo"
        actions={
          <>
            <div
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-bold ${
                isOnline ? 'bg-[#E6F2E4] text-[#0F6938]' : 'bg-[#FDE8E8] text-[#DC2626]'
              }`}
            >
              {isOnline ? (
                <>
                  <span className="w-2 h-2 rounded-full bg-[#0F6938]" />
                  <span>En línea</span>
                </>
              ) : (
                <>
                  <WifiOff className="w-3.5 h-3.5" />
                  <span>Modo local</span>
                </>
              )}
            </div>

            <button
              type="button"
              onClick={handleRefreshGPS}
              disabled={gpsLoading}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-[9px] border-[1.5px] border-[#D3D9E1] bg-white text-[#111827] hover:border-[#0F6938] text-xs font-bold cursor-pointer"
              title="Actualizar telemetría GPS"
            >
              <Crosshair className={`w-3.5 h-3.5 ${gpsLoading ? 'animate-spin text-[#0F6938]' : 'text-[#0F6938]'}`} />
              <span>{currentGps ? `±${currentGps.accuracyM}m` : 'Fijar GPS'}</span>
            </button>

            <div className="hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-[9px] bg-[#edf0f3] text-[#475569] text-xs font-semibold">
              <HardDrive className="w-3.5 h-3.5" />
              <span>{storageInfo ? formatBytes(storageInfo.usageBytes) : '0 MB'} local</span>
            </div>

            <Link
              to="/"
              className="hidden md:inline-flex items-center px-3 py-1.5 rounded-[9px] border-[1.5px] border-[#D3D9E1] bg-white text-[#135f35] text-xs font-bold hover:bg-[#f0f8f0]"
            >
              Inicio
            </Link>

            <button
              type="button"
              onClick={() => switchRole('ADMIN')}
              className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-[9px] border-[1.5px] border-[#0F6938] bg-[#0F6938] hover:bg-[#0B572E] text-white text-xs font-bold cursor-pointer"
              title="Cambiar a Vista Administrador Gerencial"
            >
              <ArrowRightLeft className="w-3.5 h-3.5" />
              <span>Admin</span>
            </button>
          </>
        }
      />

      {/* Main Screen Outlet */}
      <main className="flex-1 max-w-4xl w-full mx-auto p-4 sm:p-6">
        <Outlet />
      </main>

      {/* Clean Institutional Bottom Navigation Bar */}
      <nav
        aria-label="Navegación técnica de campo"
        className="fixed bottom-3 left-4 right-4 max-w-md mx-auto z-50 rounded-[12px] bg-[#FCFCFE] border border-[#D3D9E1] px-3 py-1.5 shadow-[0_6px_18px_rgba(15,23,42,0.12)]"
      >
        <div className="grid grid-cols-5 text-center gap-1">
          <NavLink
            to="/app"
            end
            className={({ isActive }) =>
              `flex flex-col items-center justify-center py-1.5 rounded-[9px] transition-colors ${
                isActive ? 'text-[#0F6938] font-bold bg-[#E6F2E4]' : 'text-[#475569] hover:text-[#111827] hover:bg-[#F4F8F9]'
              }`
            }
          >
            <Trees className="w-5 h-5 mb-0.5" />
            <span className="text-[11px]">Inicio</span>
          </NavLink>

          <NavLink
            to="/app/plots"
            className={({ isActive }) =>
              `flex flex-col items-center justify-center py-1.5 rounded-[9px] transition-colors ${
                isActive ? 'text-[#0F6938] font-bold bg-[#E6F2E4]' : 'text-[#475569] hover:text-[#111827] hover:bg-[#F4F8F9]'
              }`
            }
          >
            <Layers className="w-5 h-5 mb-0.5" />
            <span className="text-[11px]">Parcelas</span>
          </NavLink>

          <NavLink
            to="/app/sync"
            className={({ isActive }) =>
              `relative flex flex-col items-center justify-center py-1.5 rounded-[9px] transition-colors ${
                isActive ? 'text-[#0F6938] font-bold bg-[#E6F2E4]' : 'text-[#475569] hover:text-[#111827] hover:bg-[#F4F8F9]'
              }`
            }
          >
            <Send className="w-5 h-5 mb-0.5" />
            <span className="text-[11px]">Sincronía</span>
            {pendingCount > 0 && (
              <span className="absolute top-0.5 right-2 w-4 h-4 rounded-full bg-[#DC2626] text-white text-[10px] font-bold flex items-center justify-center">
                {pendingCount}
              </span>
            )}
          </NavLink>

          <NavLink
            to="/app/history"
            className={({ isActive }) =>
              `flex flex-col items-center justify-center py-1.5 rounded-[9px] transition-colors ${
                isActive ? 'text-[#0F6938] font-bold bg-[#E6F2E4]' : 'text-[#475569] hover:text-[#111827] hover:bg-[#F4F8F9]'
              }`
            }
          >
            <History className="w-5 h-5 mb-0.5" />
            <span className="text-[11px]">Historial</span>
          </NavLink>

          <NavLink
            to="/app/profile"
            className={({ isActive }) =>
              `flex flex-col items-center justify-center py-1.5 rounded-[9px] transition-colors ${
                isActive ? 'text-[#0F6938] font-bold bg-[#E6F2E4]' : 'text-[#475569] hover:text-[#111827] hover:bg-[#F4F8F9]'
              }`
            }
          >
            <User className="w-5 h-5 mb-0.5" />
            <span className="text-[11px]">Perfil</span>
          </NavLink>
        </div>
      </nav>
    </div>
  );
}
