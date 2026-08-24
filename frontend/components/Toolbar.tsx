"use client";

import React, { useState } from "react";
import {
  Play,
  Plus,
  Download,
  RotateCcw,
  Database,
  Target,
  Cpu,
  LineChart,
  Layers,
  FlaskConical,
  Activity,
  Sliders,
  ShieldCheck,
  FileSpreadsheet
} from "lucide-react";
import { ProtocolDetail } from "@/lib/api";

interface ToolbarProps {
  activeTab: "input" | "targeting" | "surrogate" | "evaluation";
  onTabChange: (tab: "input" | "targeting" | "surrogate" | "evaluation") => void;
  protocolDetail: ProtocolDetail | null;
  onOpenNewProtocol: () => void;
  onRunOptimization: () => void;
  batchSize: number;
  onBatchSizeChange: (size: number) => void;
  onRefreshData: () => void;
  isOptimizing?: boolean;
}

export default function Toolbar({
  activeTab,
  onTabChange,
  protocolDetail,
  onOpenNewProtocol,
  onRunOptimization,
  batchSize,
  onBatchSizeChange,
  onRefreshData,
  isOptimizing = false,
}: ToolbarProps) {
  const [activeRibbonTab, setActiveRibbonTab] = useState<"home" | "plots" | "engine">("home");

  const handleExportCSV = () => {
    if (!protocolDetail || !protocolDetail.log || protocolDetail.log.length === 0) {
      alert("No observation data available to export.");
      return;
    }

    const headers = protocolDetail.columns;
    const rows = protocolDetail.log.map((row) =>
      headers.map((col) => {
        const val = row[col];
        if (val === null || val === undefined) return '""';
        return `"${String(val).replace(/"/g, '""')}"`;
      }).join(",")
    );

    const csvContent = "data:text/csv;charset=utf-8," + [headers.join(","), ...rows].join("\n");
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute("download", `${protocolDetail.name}_experiment_log.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  return (
    <div className="w-full bg-slate-900 text-slate-100 border-b border-slate-800 font-sans shadow-md">
      {/* MATLAB Toolstrip Category Bar */}
      <div className="flex items-center justify-between px-4 pt-1 bg-slate-950/80 border-b border-slate-800 text-xs font-mono">
        <div className="flex items-center space-x-1">
          <span className="text-slate-400 font-bold px-2 py-1 text-[11px] uppercase tracking-wider flex items-center space-x-1.5 border-r border-slate-800 mr-2">
            <FlaskConical className="w-3.5 h-3.5 text-indigo-400" />
            <span className="text-indigo-300">MATLAB Workbench</span>
          </span>

          <button
            onClick={() => setActiveRibbonTab("home")}
            className={`px-3 py-1 text-[11px] font-bold uppercase tracking-wider transition-all cursor-pointer rounded-t-md ${
              activeRibbonTab === "home"
                ? "bg-slate-800 text-white border-t-2 border-indigo-500"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            HOME & ACTIONS
          </button>

          <button
            onClick={() => setActiveRibbonTab("plots")}
            className={`px-3 py-1 text-[11px] font-bold uppercase tracking-wider transition-all cursor-pointer rounded-t-md ${
              activeRibbonTab === "plots"
                ? "bg-slate-800 text-white border-t-2 border-indigo-500"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            ANALYSIS & PLOTS
          </button>

          <button
            onClick={() => setActiveRibbonTab("engine")}
            className={`px-3 py-1 text-[11px] font-bold uppercase tracking-wider transition-all cursor-pointer rounded-t-md ${
              activeRibbonTab === "engine"
                ? "bg-slate-800 text-white border-t-2 border-indigo-500"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            GP ENGINE TOOLKIT
          </button>
        </div>

        {protocolDetail && (
          <div className="hidden lg:flex items-center space-x-3 text-[11px] text-slate-400">
            <span>Protocol: <strong className="text-emerald-400">{protocolDetail.displayName}</strong></span>
            <span>•</span>
            <span>Observations: <strong className="text-white">{protocolDetail.log.length}</strong></span>
          </div>
        )}
      </div>

      {/* Ribbon Toolstrip Body */}
      <div className="px-4 py-2 bg-slate-900 flex items-center justify-between overflow-x-auto min-h-[64px]">
        {activeRibbonTab === "home" && (
          <div className="flex items-center space-x-4 text-xs font-mono">
            {/* Optimization Control Group */}
            <div className="flex items-center space-x-2 border-r border-slate-800 pr-4">
              <button
                onClick={onRunOptimization}
                disabled={isOptimizing || !protocolDetail}
                className="flex flex-col items-center justify-center px-4 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white rounded-xl transition-all cursor-pointer disabled:opacity-50 shadow-xs border border-indigo-400"
                title="Run Bayesian Optimization Engine"
              >
                <div className="flex items-center space-x-1.5 font-bold uppercase text-[11px]">
                  <Play className="w-3.5 h-3.5 fill-white" />
                  <span>{isOptimizing ? "Optimizing..." : "Run Optimization"}</span>
                </div>
                <span className="text-[9px] text-indigo-200 font-sans">Acquisition Point Vector</span>
              </button>

              <div className="flex flex-col space-y-1">
                <span className="text-[9px] font-bold text-slate-400 uppercase tracking-wider">Batch Size (N)</span>
                <div className="flex items-center space-x-1 bg-slate-800 p-0.5 rounded-lg border border-slate-700">
                  {[1, 2, 4, 8].map((n) => (
                    <button
                      key={n}
                      onClick={() => onBatchSizeChange(n)}
                      className={`px-2 py-0.5 text-[10px] font-bold rounded-md transition-all cursor-pointer ${
                        batchSize === n
                          ? "bg-indigo-600 text-white"
                          : "text-slate-300 hover:bg-slate-700"
                      }`}
                    >
                      {n}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            {/* Spec & Files Group */}
            <div className="flex items-center space-x-2 border-r border-slate-800 pr-4">
              <button
                onClick={onOpenNewProtocol}
                className="flex items-center space-x-2 px-3 py-2 bg-slate-800 hover:bg-slate-700 text-slate-100 rounded-xl border border-slate-700 transition-all cursor-pointer"
              >
                <Plus className="w-4 h-4 text-emerald-400" />
                <div className="text-left">
                  <div className="font-bold text-[11px] uppercase">New Spec</div>
                  <div className="text-[9px] text-slate-400 font-sans">Create Protocol</div>
                </div>
              </button>

              <button
                onClick={handleExportCSV}
                disabled={!protocolDetail || protocolDetail.log.length === 0}
                className="flex items-center space-x-2 px-3 py-2 bg-slate-800 hover:bg-slate-700 text-slate-100 rounded-xl border border-slate-700 transition-all cursor-pointer disabled:opacity-40"
              >
                <FileSpreadsheet className="w-4 h-4 text-amber-400" />
                <div className="text-left">
                  <div className="font-bold text-[11px] uppercase">Export CSV</div>
                  <div className="text-[9px] text-slate-400 font-sans">Provenance Log</div>
                </div>
              </button>
            </div>

            {/* Refresh & Sync */}
            <div className="flex items-center space-x-2">
              <button
                onClick={onRefreshData}
                className="flex items-center space-x-1.5 px-3 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-xl border border-slate-700 text-[11px] font-bold uppercase transition-all cursor-pointer"
              >
                <RotateCcw className="w-3.5 h-3.5 text-cyan-400" />
                <span>Sync Workbench</span>
              </button>
            </div>
          </div>
        )}

        {activeRibbonTab === "plots" && (
          <div className="flex items-center space-x-3 text-xs font-mono">
            <button
              onClick={() => onTabChange("input")}
              className={`flex items-center space-x-2 px-3 py-1.5 rounded-xl border transition-all cursor-pointer ${
                activeTab === "input"
                  ? "bg-indigo-600 text-white border-indigo-400 shadow-xs"
                  : "bg-slate-800 text-slate-300 border-slate-700 hover:bg-slate-750"
              }`}
            >
              <Database className="w-3.5 h-3.5" />
              <span>Data Entry Ledger</span>
            </button>

            <button
              onClick={() => onTabChange("targeting")}
              className={`flex items-center space-x-2 px-3 py-1.5 rounded-xl border transition-all cursor-pointer ${
                activeTab === "targeting"
                  ? "bg-indigo-600 text-white border-indigo-400 shadow-xs"
                  : "bg-slate-800 text-slate-300 border-slate-700 hover:bg-slate-750"
              }`}
            >
              <Target className="w-3.5 h-3.5" />
              <span>Bayesian Target</span>
            </button>

            <button
              onClick={() => onTabChange("surrogate")}
              className={`flex items-center space-x-2 px-3 py-1.5 rounded-xl border transition-all cursor-pointer ${
                activeTab === "surrogate"
                  ? "bg-indigo-600 text-white border-indigo-400 shadow-xs"
                  : "bg-slate-800 text-slate-300 border-slate-700 hover:bg-slate-750"
              }`}
            >
              <Cpu className="w-3.5 h-3.5" />
              <span>GP Response Surface</span>
            </button>

            <button
              onClick={() => onTabChange("evaluation")}
              className={`flex items-center space-x-2 px-3 py-1.5 rounded-xl border transition-all cursor-pointer ${
                activeTab === "evaluation"
                  ? "bg-indigo-600 text-white border-indigo-400 shadow-xs"
                  : "bg-slate-800 text-slate-300 border-slate-700 hover:bg-slate-750"
              }`}
            >
              <LineChart className="w-3.5 h-3.5" />
              <span>Pareto & Trajectory</span>
            </button>
          </div>
        )}

        {activeRibbonTab === "engine" && (
          <div className="flex items-center space-x-4 text-xs font-mono text-slate-300">
            <div className="flex items-center space-x-2 bg-slate-800 px-3 py-1.5 rounded-xl border border-slate-700">
              <Sliders className="w-3.5 h-3.5 text-cyan-400" />
              <span>Noise Model: <strong className="text-white">{protocolDetail?.noiseModel || "Gaussian"}</strong></span>
            </div>

            <div className="flex items-center space-x-2 bg-slate-800 px-3 py-1.5 rounded-xl border border-slate-700">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
              <span>Constraints: <strong className="text-white">{protocolDetail?.constraints?.length || 0} active</strong></span>
            </div>

            <div className="flex items-center space-x-2 bg-slate-800 px-3 py-1.5 rounded-xl border border-slate-700">
              <Layers className="w-3.5 h-3.5 text-indigo-400" />
              <span>Parameters: <strong className="text-white">{protocolDetail?.parameters?.length || 0} dim</strong></span>
            </div>
          </div>
        )}

        {/* Engine Status Indicator */}
        <div className="hidden sm:flex items-center space-x-2 bg-slate-950 px-3 py-1 rounded-full border border-slate-800 text-[11px] font-mono text-slate-300">
          <Activity className="w-3.5 h-3.5 text-emerald-400 animate-pulse" />
          <span>BO Kernel Active</span>
        </div>
      </div>
    </div>
  );
}
