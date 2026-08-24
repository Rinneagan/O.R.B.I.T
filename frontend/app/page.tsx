"use client";

import React, { useState, useEffect } from "react";
import Navbar from "@/components/Navbar";
import Sidebar from "@/components/Sidebar";
import DataInputTab from "@/components/DataInputTab";
import TargetingTab from "@/components/TargetingTab";
import SurrogateModelTab from "@/components/SurrogateModelTab";
import EvaluationTab from "@/components/EvaluationTab";
import { ProtocolSummary, ProtocolDetail, fetchProtocols, fetchProtocolDetail } from "@/lib/api";
import { Database, Target, Cpu, LineChart } from "lucide-react";

export default function HomePage() {
  const [protocols, setProtocols] = useState<ProtocolSummary[]>([]);
  const [activeConfig, setActiveConfig] = useState<string | null>(null);
  const [protocolDetail, setProtocolDetail] = useState<ProtocolDetail | null>(null);
  const [activeTab, setActiveTab] = useState<"input" | "targeting" | "surrogate" | "evaluation">("input");
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const [isBuilderOpen, setIsBuilderOpen] = useState(false);
  const [recommendationFillData, setRecommendationFillData] = useState<Record<string, any> | null>(null);

  const loadProtocols = async () => {
    try {
      const list = await fetchProtocols();
      setProtocols(list);
      if (list.length > 0 && !activeConfig) {
        setActiveConfig(list[0].filename);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const loadActiveDetail = async () => {
    if (!activeConfig) return;
    try {
      const detail = await fetchProtocolDetail(activeConfig);
      setProtocolDetail(detail);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    loadProtocols();
  }, []);

  useEffect(() => {
    if (activeConfig) {
      loadActiveDetail();
    }
  }, [activeConfig]);

  const handleFillRecommendation = (rec: Record<string, any>) => {
    setRecommendationFillData(rec);
    setActiveTab("input");
  };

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
    <div className="min-h-screen bg-white flex flex-col font-sans">
      <Navbar
        activeProtocolName={protocolDetail?.displayName}
        protocolDetail={protocolDetail}
        onToggleSidebar={() => setIsSidebarOpen(!isSidebarOpen)}
        onOpenNewProtocol={() => setIsBuilderOpen(true)}
        onExportCSV={handleExportCSV}
        onRefreshData={() => {
          loadProtocols();
          loadActiveDetail();
        }}
      />

      <div className="flex-1 flex overflow-hidden">
        <Sidebar
          protocols={protocols}
          activeConfig={activeConfig}
          protocolDetail={protocolDetail}
          onSelectProtocol={(filename) => {
            setActiveConfig(filename);
            setRecommendationFillData(null);
          }}
          onRefreshProtocols={loadProtocols}
          isOpen={isSidebarOpen}
          onClose={() => setIsSidebarOpen(false)}
          isBuilderOpen={isBuilderOpen}
          onToggleBuilder={(open) => setIsBuilderOpen(open)}
        />

        <main className="flex-1 p-8 overflow-y-auto max-w-6xl mx-auto space-y-6">
          {protocolDetail ? (
            <>
              {/* Architectural Protocol Header */}
              <div className="border-b border-slate-300 pb-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h1 className="text-2xl font-bold text-slate-900 tracking-tight">{protocolDetail.displayName}</h1>
                  <div className="flex items-center space-x-3 text-[11px] font-mono text-slate-600 mt-1">
                    <span>Noise Model: <strong className="text-slate-900">{protocolDetail.noiseModel}</strong></span>
                    <span>•</span>
                    <span>Parameters: <strong className="text-slate-900">{protocolDetail.parameters.length}</strong></span>
                    <span>•</span>
                    <span>Observations: <strong className="text-slate-900">{protocolDetail.log.length}</strong></span>
                  </div>
                </div>
              </div>

              {/* Architectural Precision Tab Strip */}
              <div className="flex border-b border-slate-300 space-x-8 text-xs font-mono">
                <button
                  onClick={() => setActiveTab("input")}
                  className={`flex items-center space-x-2 py-3 px-2 font-bold border-b-2 rounded-t-lg transition-all cursor-pointer uppercase tracking-wider ${
                    activeTab === "input"
                      ? "border-slate-900 text-slate-900 bg-slate-50/50"
                      : "border-transparent text-slate-500 hover:text-slate-900 hover:bg-slate-50/30"
                  }`}
                >
                  <Database className="w-3.5 h-3.5" />
                  <span>Data Entry</span>
                </button>

                <button
                  onClick={() => setActiveTab("targeting")}
                  className={`flex items-center space-x-2 py-3 px-2 font-bold border-b-2 rounded-t-lg transition-all cursor-pointer uppercase tracking-wider ${
                    activeTab === "targeting"
                      ? "border-slate-900 text-slate-900 bg-slate-50/50"
                      : "border-transparent text-slate-500 hover:text-slate-900 hover:bg-slate-50/30"
                  }`}
                >
                  <Target className="w-3.5 h-3.5" />
                  <span>Bayesian Targeting</span>
                </button>

                <button
                  onClick={() => setActiveTab("surrogate")}
                  className={`flex items-center space-x-2 py-3 px-2 font-bold border-b-2 rounded-t-lg transition-all cursor-pointer uppercase tracking-wider ${
                    activeTab === "surrogate"
                      ? "border-slate-900 text-slate-900 bg-slate-50/50"
                      : "border-transparent text-slate-500 hover:text-slate-900 hover:bg-slate-50/30"
                  }`}
                >
                  <Cpu className="w-3.5 h-3.5" />
                  <span>Surrogate Surface</span>
                </button>

                <button
                  onClick={() => setActiveTab("evaluation")}
                  className={`flex items-center space-x-2 py-3 px-2 font-bold border-b-2 rounded-t-lg transition-all cursor-pointer uppercase tracking-wider ${
                    activeTab === "evaluation"
                      ? "border-slate-900 text-slate-900 bg-slate-50/50"
                      : "border-transparent text-slate-500 hover:text-slate-900 hover:bg-slate-50/30"
                  }`}
                >
                  <LineChart className="w-3.5 h-3.5" />
                  <span>Campaign Evaluation</span>
                </button>
              </div>

              {/* Active Tab View */}
              {activeTab === "input" && (
                <DataInputTab
                  protocol={protocolDetail}
                  configName={activeConfig!}
                  onRefresh={loadActiveDetail}
                  fillData={recommendationFillData}
                />
              )}

              {activeTab === "targeting" && (
                <TargetingTab
                  protocol={protocolDetail}
                  configName={activeConfig!}
                  onFillRecommendation={handleFillRecommendation}
                />
              )}

              {activeTab === "surrogate" && (
                <SurrogateModelTab
                  protocol={protocolDetail}
                  configName={activeConfig!}
                />
              )}

              {activeTab === "evaluation" && (
                <EvaluationTab
                  protocol={protocolDetail}
                  configName={activeConfig!}
                />
              )}
            </>
          ) : (
            <div className="p-12 text-center text-xs font-mono text-slate-500 bg-slate-50 border border-slate-300 rounded-2xl shadow-xs">
              Select or create an experimental protocol specification from the navigation panel.
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
