import {
  CheckCircle2,
  AlertTriangle,
  HelpCircle,
  Clock,
  HardDrive,
  Search,
  Check,
  XCircle,
  RefreshCw,
} from 'lucide-react';
import type { TriageClassification, AuditWorkflowStatus, SubsidyDecisionStatus, SyncStatus } from '../../types';

export function TriageBadge({ status }: { status: TriageClassification }) {
  switch (status) {
    case 'NORMAL':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#E6F2E4] text-[#0F6938]">
          <span className="w-2 h-2 rounded-full bg-[#0F6938]" />
          Normal
        </span>
      );
    case 'ANOMALY':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#FDE8E8] text-[#DC2626]">
          <AlertTriangle className="w-3.5 h-3.5 text-[#DC2626]" />
          Alerta fenológica
        </span>
      );
    case 'INCONCLUSIVE':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#FEF3C7] text-[#92400E]">
          <HelpCircle className="w-3.5 h-3.5 text-[#92400E]" />
          No concluyente
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#eef1f4] text-[#5c6778]">
          <span className="w-2 h-2 rounded-full bg-[#5c6778]" />
          {status}
        </span>
      );
  }
}

export function AuditStatusBadge({ status }: { status: AuditWorkflowStatus }) {
  switch (status) {
    case 'COMPLETADA':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#E6F2E4] text-[#0F6938]">
          <CheckCircle2 className="w-3.5 h-3.5 text-[#0F6938]" />
          Completada
        </span>
      );
    case 'EN_CURSO':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#FEF3C7] text-[#92400E]">
          <span className="w-2 h-2 rounded-full bg-[#92400E]" />
          En curso
        </span>
      );
    case 'GUARDADA_LOCALMENTE':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#edf0f3] text-[#475569]">
          <HardDrive className="w-3.5 h-3.5 text-[#475569]" />
          Almacén local
        </span>
      );
    case 'CON_INCIDENCIA':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#FDE8E8] text-[#DC2626]">
          <AlertTriangle className="w-3.5 h-3.5 text-[#DC2626]" />
          Con incidencia
        </span>
      );
    case 'EN_REVISION':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#FEF3C7] text-[#92400E]">
          <Search className="w-3.5 h-3.5 text-[#92400E]" />
          En revisión
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#eef1f4] text-[#5c6778]">
          <Clock className="w-3.5 h-3.5 text-[#5c6778]" />
          Pendiente
        </span>
      );
  }
}

export function SubsidyBadge({ status }: { status: SubsidyDecisionStatus }) {
  switch (status) {
    case 'APROBADO':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#E6F2E4] text-[#0F6938]">
          <Check className="w-3.5 h-3.5 text-[#0F6938]" />
          Aprobado
        </span>
      );
    case 'RECHAZADO':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#FDE8E8] text-[#DC2626]">
          <XCircle className="w-3.5 h-3.5 text-[#DC2626]" />
          Rechazado
        </span>
      );
    case 'ELEGIBLE':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#E6F2E4] text-[#0F6938]">
          <CheckCircle2 className="w-3.5 h-3.5 text-[#0F6938]" />
          Elegible
        </span>
      );
    case 'NO_ELEGIBLE':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#FDE8E8] text-[#DC2626]">
          <XCircle className="w-3.5 h-3.5 text-[#DC2626]" />
          No elegible
        </span>
      );
    case 'EN_REVISION':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#FEF3C7] text-[#92400E]">
          <Search className="w-3.5 h-3.5 text-[#92400E]" />
          En revisión
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#eef1f4] text-[#5c6778]">
          <Clock className="w-3.5 h-3.5 text-[#5c6778]" />
          Pendiente
        </span>
      );
  }
}

export function SyncBadge({ status }: { status: SyncStatus }) {
  switch (status) {
    case 'SYNCED':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#E6F2E4] text-[#0F6938]">
          <Check className="w-3 h-3 text-[#0F6938]" />
          Sincronizado
        </span>
      );
    case 'UPLOADING':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#FEF3C7] text-[#92400E]">
          <RefreshCw className="w-3 h-3 text-[#92400E] animate-spin" />
          Transmitiendo
        </span>
      );
    case 'ERROR':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#FDE8E8] text-[#DC2626]">
          <AlertTriangle className="w-3 h-3 text-[#DC2626]" />
          Error de sincronización
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-[#eef1f4] text-[#5c6778]">
          <Clock className="w-3 h-3 text-[#5c6778]" />
          Pendiente local
        </span>
      );
  }
}
