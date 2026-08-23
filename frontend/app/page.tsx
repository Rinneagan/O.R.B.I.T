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
  const [loading, setLoading] = useState(true);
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
    } finally {
      setLoading(false);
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

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center font-sans text-slate-500 text-sm">
        Initializing O.R.B.I.T. Web Application...
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col font-sans">
      <Navbar
        activeProtocolName={protocolDetail?.displayName}
        onToggleSidebar={() => setIsSidebarOpen(!isSidebarOpen)}
      />

      <div className="flex-1 flex overflow-hidden">
        <Sidebar
          protocols={protocols}
          activeConfig={activeConfig}
          onSelectProtocol={(filename) => {
            setActiveConfig(filename);
            setRecommendationFillData(null);
          }}
          onRefreshProtocols={loadProtocols}
          isOpen={isSidebarOpen}
          onClose={() => setIsSidebarOpen(false)}
        />

        <main className="flex-1 p-8 overflow-y-auto max-w-6xl mx-auto space-y-6">
          {protocolDetail ? (
            <>
              {/* Header Title */}
              <div className="border-b border-slate-200 pb-4">
                <h1 className="text-2xl font-bold text-slate-900 tracking-tight">{protocolDetail.displayName}</h1>
                <p className="text-xs text-slate-500 mt-1">
                  Noise model: <span className="font-semibold text-slate-700">{protocolDetail.noiseModel}</span>
                </p>
              </div>

              {/* Navigation Tabs */}
              <div className="flex border-b border-slate-200 space-x-6 text-sm">
                <button
                  onClick={() => setActiveTab("input")}
                  className={`flex items-center space-x-2 py-2.5 font-medium border-b-2 transition-colors cursor-pointer ${
                    activeTab === "input"
                      ? "border-slate-900 text-slate-900"
                      : "border-transparent text-slate-500 hover:text-slate-800"
                  }`}
                >
                  <Database className="w-4 h-4" />
                  <span>Data input</span>
                </button>

                <button
                  onClick={() => setActiveTab("targeting")}
                  className={`flex items-center space-x-2 py-2.5 font-medium border-b-2 transition-colors cursor-pointer ${
                    activeTab === "targeting"
                      ? "border-slate-900 text-slate-900"
                      : "border-transparent text-slate-500 hover:text-slate-800"
                  }`}
                >
                  <Target className="w-4 h-4" />
                  <span>Targeting</span>
                </button>

                <button
                  onClick={() => setActiveTab("surrogate")}
                  className={`flex items-center space-x-2 py-2.5 font-medium border-b-2 transition-colors cursor-pointer ${
                    activeTab === "surrogate"
                      ? "border-slate-900 text-slate-900"
                      : "border-transparent text-slate-500 hover:text-slate-800"
                  }`}
                >
                  <Cpu className="w-4 h-4" />
                  <span>Surrogate model</span>
                </button>

                <button
                  onClick={() => setActiveTab("evaluation")}
                  className={`flex items-center space-x-2 py-2.5 font-medium border-b-2 transition-colors cursor-pointer ${
                    activeTab === "evaluation"
                      ? "border-slate-900 text-slate-900"
                      : "border-transparent text-slate-500 hover:text-slate-800"
                  }`}
                >
                  <LineChart className="w-4 h-4" />
                  <span>Evaluation</span>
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
                <SurrogateModelTab protocol={protocolDetail} configName={activeConfig!} />
              )}

              {activeTab === "evaluation" && (
                <EvaluationTab protocol={protocolDetail} configName={activeConfig!} />
              )}
            </>
          ) : (
            <div className="py-24 text-center text-slate-400 text-sm">
              Select or create a protocol to begin trial optimization.
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
