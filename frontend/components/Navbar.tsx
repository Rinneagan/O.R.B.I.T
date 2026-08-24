"use client";

import React from "react";
import { Activity, FlaskConical, Menu, Plus, RotateCcw, FileSpreadsheet } from "lucide-react";
import { ProtocolDetail } from "@/lib/api";

interface NavbarProps {
  activeProtocolName?: string;
  protocolDetail?: ProtocolDetail | null;
  onToggleSidebar: () => void;
  onOpenNewProtocol?: () => void;
  onExportCSV?: () => void;
  onRefreshData?: () => void;
}

export default function Navbar({
  activeProtocolName,
  protocolDetail,
  onToggleSidebar,
  onOpenNewProtocol,
  onExportCSV,
  onRefreshData,
}: NavbarProps) {
  return (
    <header className="w-full bg-slate-900 text-slate-100 border-b border-slate-700 px-5 py-2.5 flex items-center justify-between sticky top-0 z-30 font-sans">
      <div className="flex items-center space-x-4">
        <button
          onClick={onToggleSidebar}
          className="p-1.5 text-slate-300 hover:text-white hover:bg-slate-800 rounded-xs transition-colors focus:outline-hidden cursor-pointer border border-slate-700"
          title="Toggle Sidebar Panel"
        >
          <Menu className="w-4 h-4" />
        </button>

        <div className="flex items-center space-x-3 font-mono">
          <div className="flex items-center space-x-2">
            <FlaskConical className="w-4 h-4 text-indigo-400" />
            <span className="font-bold text-base tracking-tight text-white uppercase">O.R.B.I.T.</span>
          </div>
          <span className="hidden md:inline-block text-[11px] text-slate-400 border-l border-slate-700 pl-3 uppercase tracking-widest font-semibold">
            Scientific Optimization Console v1.0
          </span>
        </div>

        {activeProtocolName && (
          <div className="hidden sm:flex items-center space-x-2 text-[11px] font-mono bg-slate-800/90 border border-slate-700 text-slate-200 px-2.5 py-0.5 rounded-xs">
            <span className="text-slate-400 uppercase tracking-wider">Protocol:</span>
            <span className="font-bold text-emerald-400">{activeProtocolName}</span>
          </div>
        )}
      </div>

      <div className="flex items-center space-x-2.5 font-mono">
        {onRefreshData && (
          <button
            onClick={onRefreshData}
            className="hidden sm:flex items-center space-x-1.5 px-2.5 py-1 text-[11px] font-bold uppercase text-slate-300 hover:text-white bg-slate-800 hover:bg-slate-700 border border-slate-700 rounded-xs transition-colors cursor-pointer"
            title="Sync Data & Refit Model"
          >
            <RotateCcw className="w-3.5 h-3.5 text-cyan-400" />
            <span>Sync Engine</span>
          </button>
        )}

        {onExportCSV && (
          <button
            onClick={onExportCSV}
            disabled={!protocolDetail || !protocolDetail.log || protocolDetail.log.length === 0}
            className="flex items-center space-x-1.5 px-2.5 py-1 text-[11px] font-bold uppercase text-slate-200 bg-slate-800 hover:bg-slate-700 border border-slate-700 rounded-xs transition-colors cursor-pointer disabled:opacity-40"
            title="Export Observation Ledger (CSV)"
          >
            <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-400" />
            <span>Export CSV</span>
          </button>
        )}

        {onOpenNewProtocol && (
          <button
            onClick={onOpenNewProtocol}
            className="flex items-center space-x-1.5 px-3 py-1 text-[11px] font-bold uppercase text-white bg-indigo-700 hover:bg-indigo-600 border border-indigo-600 rounded-xs transition-colors cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>New Protocol</span>
          </button>
        )}

        <div className="flex items-center space-x-2 text-[11px] text-slate-300 bg-slate-950 border border-slate-800 px-2.5 py-1 rounded-xs">
          <Activity className="w-3.5 h-3.5 text-emerald-400 animate-pulse" />
          <span className="font-semibold uppercase tracking-wider hidden lg:inline-block">Engine: Ready</span>
        </div>
      </div>
    </header>
  );
}
