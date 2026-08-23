"use client";

import React from "react";
import { Activity, FlaskConical, Server } from "lucide-react";

interface NavbarProps {
  activeProtocolName?: string;
  onToggleSidebar: () => void;
}

export default function Navbar({ activeProtocolName, onToggleSidebar }: NavbarProps) {
  return (
    <header className="w-full bg-white border-b border-slate-200 px-6 py-3.5 flex items-center justify-between shadow-xs sticky top-0 z-30">
      <div className="flex items-center space-x-4">
        <button
          onClick={onToggleSidebar}
          className="p-1.5 text-slate-600 hover:text-slate-900 hover:bg-slate-100 rounded transition-colors focus:outline-hidden"
          title="Toggle Sidebar"
        >
          <FlaskConical className="w-5 h-5 text-slate-800" />
        </button>

        <div className="flex items-center space-x-2">
          <span className="font-bold text-lg text-slate-900 tracking-tight">O.R.B.I.T.</span>
          <span className="text-xs text-slate-400 font-mono border-l border-slate-200 pl-2">Console v1.0</span>
        </div>

        {activeProtocolName && (
          <div className="hidden sm:flex items-center space-x-2 text-xs bg-slate-100 border border-slate-200 text-slate-700 px-2.5 py-1 rounded">
            <span className="text-slate-400 font-medium">Protocol:</span>
            <span className="font-semibold text-slate-900">{activeProtocolName}</span>
          </div>
        )}
      </div>

      <div className="flex items-center space-x-4">
        <div className="flex items-center space-x-1.5 text-xs text-emerald-600 font-medium bg-emerald-50 border border-emerald-200 px-2.5 py-1 rounded">
          <Activity className="w-3.5 h-3.5 animate-pulse text-emerald-500" />
          <span>Engine Online</span>
        </div>
      </div>
    </header>
  );
}
