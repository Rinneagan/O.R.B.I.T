"use client";

import React, { useState, useEffect } from "react";
import { ProtocolDetail, SurrogateResponse, DiagnosticsResponse, fetchSurrogateModel, fetchDiagnostics } from "@/lib/api";
import PlotlyChart from "./PlotlyChart";
import { Info, Activity, CheckCircle2 } from "lucide-react";

interface SurrogateModelTabProps {
  protocol: ProtocolDetail;
  configName: string;
}

export default function SurrogateModelTab({ protocol, configName }: SurrogateModelTabProps) {
  const [data, setData] = useState<SurrogateResponse | null>(null);
  const [diagnostics, setDiagnostics] = useState<DiagnosticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    setLoading(true);
    setError("");

    Promise.all([
      fetchSurrogateModel(configName),
      fetchDiagnostics(configName).catch(() => null)
    ])
      .then(([surrogateRes, diagRes]) => {
        setData(surrogateRes);
        if (diagRes) setDiagnostics(diagRes);
      })
      .catch((err) => setError(err.message || "Failed to load surrogate model"))
      .finally(() => setLoading(false));
  }, [configName]);

  if (loading) {
    return (
      <div className="bg-white border border-slate-300 rounded-2xl p-12 text-center text-slate-500 text-xs font-mono shadow-xs">
        Fitting Gaussian Process & evaluating Leave-One-Out diagnostics...
      </div>
    );
  }

  if (error || !data || data.status !== "success") {
    return (
      <div className="bg-white border border-slate-300 rounded-2xl p-6 font-sans shadow-xs">
        <div className="p-4 bg-slate-50 border border-slate-300 rounded-xl text-slate-700 text-xs font-mono flex items-center space-x-2">
          <Info className="w-4 h-4 text-slate-500 shrink-0" />
          <span>{data?.message || error || "Insufficient completed data to render surrogate model surface."}</span>
        </div>
      </div>
    );
  }

  const p1 = data.p1!;
  const p2 = data.p2!;
  const obj = data.objective!;

  const scatter3DData = [
    {
      x: data.observations?.map((o) => o[p1.name]),
      y: data.observations?.map((o) => o[p2.name]),
      z: data.observations?.map((o) => o[obj.name]),
      type: "scatter3d",
      mode: "markers",
      marker: { size: 6, color: "#dc2626", opacity: 0.9 },
      name: "Observations",
    },
  ];

  const surface3DData = [
    {
      z: data.zMean,
      x: p1.vals,
      y: p2.vals,
      type: "surface",
      colorscale: "Viridis",
      colorbar: { title: `Mean ${obj.displayName}` },
    },
    ...scatter3DData,
  ];

  const heatmapData = [
    {
      z: data.zStd,
      x: p1.vals,
      y: p2.vals,
      type: "contour",
      colorscale: "Blues",
      colorbar: { title: "Std Dev (σ)" },
    },
  ];

  return (
    <div className="space-y-6 font-sans">
      {/* LOO Diagnostics Header */}
      {diagnostics && diagnostics.status === "success" && diagnostics.metrics && (
        <div className="bg-white border border-slate-300 rounded-2xl p-6 space-y-4 shadow-xs">
          <div className="flex items-center justify-between border-b border-slate-200 pb-3 font-mono">
            <h3 className="text-xs font-bold text-slate-900 uppercase tracking-wider flex items-center space-x-2">
              <Activity className="w-4 h-4 text-indigo-700" />
              <span>Surrogate Model LOO Diagnostics ({diagnostics.nSamples} Observations)</span>
            </h3>
            <span className="text-[11px] font-bold text-emerald-800 bg-emerald-50 border border-emerald-300 px-3 py-0.5 rounded-full flex items-center space-x-1 uppercase tracking-wider">
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>Validated</span>
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 font-mono">
            <div className="bg-slate-50 border border-slate-300 p-4 rounded-xl">
              <div className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">R² Fit Score</div>
              <div className="text-2xl font-bold text-slate-900 mt-1">{diagnostics.metrics.r2Score.toFixed(3)}</div>
            </div>

            <div className="bg-slate-50 border border-slate-300 p-4 rounded-xl">
              <div className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">MAE (Error)</div>
              <div className="text-2xl font-bold text-slate-900 mt-1">{diagnostics.metrics.mae.toFixed(2)}</div>
            </div>

            <div className="bg-slate-50 border border-slate-300 p-4 rounded-xl">
              <div className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">RMSE</div>
              <div className="text-2xl font-bold text-slate-900 mt-1">{diagnostics.metrics.rmse.toFixed(2)}</div>
            </div>

            <div className="bg-slate-50 border border-slate-300 p-4 rounded-xl">
              <div className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">95% PICP Coverage</div>
              <div className="text-2xl font-bold text-indigo-900 mt-1">{diagnostics.metrics.picpCoverage.toFixed(1)}%</div>
            </div>
          </div>
        </div>
      )}

      {/* Surface & Heatmap Card */}
      <div className="bg-white border border-slate-300 rounded-2xl p-6 space-y-6 shadow-xs">
        <div className="border-b border-slate-200 pb-3">
          <h3 className="text-base font-bold text-slate-900">Gaussian Process Response Surface</h3>
          <p className="text-xs text-slate-500 font-mono mt-1">
            Displaying 2D surface for <span className="font-semibold text-slate-900">{p1.displayName}</span> vs{" "}
            <span className="font-semibold text-slate-900">{p2.displayName}</span>
          </p>
        </div>

        <div className="space-y-3">
          <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider font-mono">Predictive Mean Surface (µ)</h4>
          <div className="border border-slate-300 bg-white overflow-hidden rounded-xl shadow-xs" style={{ height: "480px" }}>
            <PlotlyChart
              data={surface3DData}
              layout={{
                autosize: true,
                margin: { l: 20, r: 20, b: 20, t: 20 },
                paper_bgcolor: "#FFFFFF",
                plot_bgcolor: "#FFFFFF",
                scene: {
                  xaxis: { title: p1.displayName },
                  yaxis: { title: p2.displayName },
                  zaxis: { title: obj.displayName },
                },
              }}
            />
          </div>
        </div>

        <div className="space-y-3 pt-4 border-t border-slate-200">
          <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider font-mono">Model Uncertainty Contour (Standard Deviation σ)</h4>
          <div className="border border-slate-300 bg-white overflow-hidden rounded-xl shadow-xs" style={{ height: "400px" }}>
            <PlotlyChart
              data={heatmapData}
              layout={{
                autosize: true,
                margin: { l: 40, r: 40, b: 40, t: 30 },
                paper_bgcolor: "#FFFFFF",
                plot_bgcolor: "#FFFFFF",
                xaxis: { title: p1.displayName },
                yaxis: { title: p2.displayName },
              }}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
