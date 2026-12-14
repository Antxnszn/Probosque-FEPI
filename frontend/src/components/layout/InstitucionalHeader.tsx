import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { Trees } from 'lucide-react';

interface InstitucionalHeaderProps {
  chipTitle: string;
  chipSubtitle?: string;
  actions?: ReactNode;
}

export function BosqueInstitucional() {
  return (
    <svg
      className="pointer-events-none absolute right-0 bottom-0 h-[90px] w-[560px] opacity-80 sm:opacity-100"
      viewBox="0 0 560 90"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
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

export function InstitucionalHeader({ chipTitle, chipSubtitle, actions }: InstitucionalHeaderProps) {
  return (
    <header className="bg-white border-b border-[#e6e9ec] min-h-[90px] px-4 sm:px-7 py-3 flex flex-wrap items-center gap-4 sm:gap-7 relative overflow-hidden">
      <Link to="/" className="font-extrabold text-[15px] leading-[1.15] text-[#111827] flex items-center gap-3 z-10 hover:opacity-85 transition-opacity">
        <div
          className="w-[44px] h-[52px] border-[3px] border-double border-[#333333] rounded-[6px_6px_12px_12px] grid place-items-center text-[#0F6938] bg-[#F4F8F9]"
          aria-hidden="true"
        >
          <Trees className="w-5 h-5" />
        </div>
        <span>
          GOBIERNO DEL
          <br />
          ESTADO DE MÉXICO
        </span>
      </Link>

      <div className="hidden sm:block w-px h-[50px] bg-[#bfc6d0] z-10" aria-hidden="true" />

      <Link to="/" className="text-[24px] font-black tracking-[-1px] leading-none text-[#111827] z-10">
        PROB<span className="text-[#0F6938]">O</span>SQUE
        <small className="block text-center text-[12px] font-normal tracking-normal text-[#475569] mt-1.5">
          Estado de México
        </small>
      </Link>

      <div className="hidden md:flex bg-[#edf0f3] rounded-[12px] px-4 py-2 z-10 flex-col justify-center gap-0.5 leading-[1.15] max-w-[280px]">
        <strong className="text-[14px] font-extrabold text-[#111827] truncate">{chipTitle}</strong>
        {chipSubtitle ? (
          <small className="text-[12px] font-medium text-[#475569] truncate">{chipSubtitle}</small>
        ) : null}
      </div>

      {actions ? <div className="ml-auto z-10 flex items-center gap-2 flex-wrap">{actions}</div> : null}

      <BosqueInstitucional />
    </header>
  );
}
