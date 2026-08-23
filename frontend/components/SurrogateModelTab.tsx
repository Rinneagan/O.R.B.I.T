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
      <div className="bg-white border border-slate-200 rounded-xl p-12 text-center text-slate-500 text-xs font-sans shadow-sm">
        Fitting Gaussian Process & evaluating Leave-One-Out diagnostics...
      </div>
    );
  }

  if (error || !data || data.status !== "success") {
    return (
      <div className="bg-white border border-slate-200 rounded-xl p-6 font-sans shadow-sm">
        <div className="p-4 bg-slate-50 border border-slate-200 text-slate-600 text-xs rounded-lg flex items-center space-x-2">
          <Info className="w-4 h-4 text-slate-400 shrink-0" />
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
      marker: { size: 6, color: "#ef4444", opacity: 0.9 },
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
    <div className="space-y-8 font-sans">
      {/* LOO Diagnostics Header */}
      {diagnostics && diagnostics.status === "success" && diagnostics.metrics && (
        <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h3 className="text-sm font-bold text-slate-900 flex items-center space-x-2">
              <Activity className="w-4 h-4 text-indigo-600" />
              <span>Surrogate Diagnostics & LOO Cross-Validation ({diagnostics.nSamples} Observations)</span>
            </h3>
            <span className="text-xs font-semibold text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-1 rounded-md flex items-center space-x-1">
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>Validated fit</span>
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="bg-slate-50 border border-slate-200 rounded-xl p-4">
              <div className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">R² Fit Score</div>
              <div className="text-2xl font-bold text-slate-900 mt-1">{diagnostics.metrics.r2Score.toFixed(3)}</div>
            </div>

            <div className="bg-slate-50 border border-slate-200 rounded-xl p-4">
              <div className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">MAE (Error)</div>
              <div className="text-2xl font-bold text-slate-900 mt-1">{diagnostics.metrics.mae.toFixed(2)}</div>
            </div>

            <div className="bg-slate-50 border border-slate-200 rounded-xl p-4">
              <div className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">RMSE</div>
              <div className="text-2xl font-bold text-slate-900 mt-1">{diagnostics.metrics.rmse.toFixed(2)}</div>
            </div>

            <div className="bg-slate-50 border border-slate-200 rounded-xl p-4">
              <div className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">95% PICP Coverage</div>
              <div className="text-2xl font-bold text-indigo-600 mt-1">{diagnostics.metrics.picpCoverage.toFixed(1)}%</div>
            </div>
          </div>
        </div>
      )}

      {/* Surface & Heatmap Card */}
      <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-6">
        <div className="border-b border-slate-100 pb-3">
          <h3 className="text-lg font-bold text-slate-900">Gaussian Process Response Surface</h3>
          <p className="text-xs text-slate-500 mt-1">
            Displaying 2D surface for <span className="font-semibold text-slate-800">{p1.displayName}</span> vs{" "}
            <span className="font-semibold text-slate-800">{p2.displayName}</span>
          </p>
        </div>

        <div className="space-y-3">
          <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider">Predictive Mean Response Surface</h4>
          <div className="border border-slate-200 rounded-xl bg-white overflow-hidden shadow-2xs" style={{ height: "480px" }}>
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

        <div className="space-y-3 pt-4 border-t border-slate-100">
          <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider">Model Uncertainty Contour (Standard Deviation σ)</h4>
          <div className="border border-slate-200 rounded-xl bg-white overflow-hidden shadow-2xs" style={{ height: "400px" }}>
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
