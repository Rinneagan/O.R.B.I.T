"use client";

import React, { useState, useEffect } from "react";
import { ProtocolDetail, EvaluationResponse, ParetoResponse, fetchEvaluation, fetchParetoFrontier } from "@/lib/api";
import PlotlyChart from "./PlotlyChart";
import { Award, Layers, TrendingUp, Compass } from "lucide-react";

interface EvaluationTabProps {
  protocol: ProtocolDetail;
  configName: string;
}

export default function EvaluationTab({ protocol, configName }: EvaluationTabProps) {
  const [data, setData] = useState<EvaluationResponse | null>(null);
  const [paretoData, setParetoData] = useState<ParetoResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      fetchEvaluation(configName),
      fetchParetoFrontier(configName).catch(() => null)
    ])
      .then(([evalRes, paretoRes]) => {
        setData(evalRes);
        if (paretoRes) setParetoData(paretoRes);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [configName]);

  if (loading) {
    return (
      <div className="bg-white border border-slate-300 rounded-2xl p-12 text-center text-slate-500 text-xs font-mono shadow-xs">
        Loading campaign metrics & Pareto trade-off frontier...
      </div>
    );
  }

  if (!data) return null;

  const convChartData = [
    {
      x: data.convergenceHistory.map((h) => h.step),
      y: data.convergenceHistory.map((h) => h.bestObserved),
      type: "scatter",
      mode: "lines+markers",
      name: "Best Observed",
      line: { color: "#1e1b4b", width: 2.5 },
      marker: { color: "#312e81", size: 6 },
    },
  ];

  return (
    <div className="space-y-6 font-sans">
      <div className="bg-white border border-slate-300 rounded-2xl p-6 space-y-6 shadow-xs">
        <h3 className="text-base font-bold text-slate-900">Campaign Performance & Evaluation</h3>

        {/* Metric Cards */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 font-mono">
          <div className="bg-slate-50 border border-slate-300 p-4 rounded-xl flex items-center space-x-4">
            <div className="p-2.5 bg-white border border-slate-300 rounded-lg text-slate-900 shadow-xs">
              <Layers className="w-5 h-5" />
            </div>
            <div>
              <div className="text-[11px] text-slate-500 font-bold uppercase tracking-wider">Completed Trials</div>
              <div className="text-2xl font-bold text-slate-900">{data.totalCompleted}</div>
            </div>
          </div>

          <div className="bg-slate-50 border border-slate-300 p-4 rounded-xl flex items-center space-x-4">
            <div className="p-2.5 bg-white border border-slate-300 rounded-lg text-slate-900 shadow-xs">
              <Award className="w-5 h-5 text-indigo-700" />
            </div>
            <div>
              <div className="text-[11px] text-slate-500 font-bold uppercase tracking-wider">Best {data.objectiveName}</div>
              <div className="text-2xl font-bold text-slate-900">{data.bestObserved.toFixed(2)}</div>
            </div>
          </div>

          <div className="bg-slate-50 border border-slate-300 p-4 rounded-xl flex items-center space-x-4">
            <div className="p-2.5 bg-white border border-slate-300 rounded-lg text-slate-900 shadow-xs">
              <Compass className="w-5 h-5 text-emerald-700" />
            </div>
            <div>
              <div className="text-[11px] text-slate-500 font-bold uppercase tracking-wider">Pareto Frontier Set</div>
              <div className="text-2xl font-bold text-slate-900">{paretoData?.paretoCount ?? 1}</div>
            </div>
          </div>
        </div>

        {/* Pareto Frontier Table */}
        {paretoData && paretoData.status === "success" && paretoData.paretoPoints && paretoData.paretoPoints.length > 0 && (
          <div className="space-y-3 border-t border-slate-200 pt-6">
            <div className="flex items-center justify-between font-mono">
              <div className="flex items-center space-x-2">
                <Compass className="w-4 h-4 text-slate-800" />
                <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider">Pareto Non-Dominated Frontier Ledger</h4>
              </div>
              <span className="text-[11px] text-slate-500">
                {paretoData.paretoCount} Pareto points / {paretoData.totalCompleted} total
              </span>
            </div>

            <div className="overflow-x-auto border border-slate-300 bg-white rounded-xl">
              <table className="min-w-full divide-y divide-slate-200 text-xs font-mono">
                <thead className="bg-slate-100">
                  <tr>
                    <th className="px-4 py-2.5 text-left font-bold text-slate-800 uppercase tracking-wider">Trial #</th>
                    {protocol.parameters.map((p) => (
                      <th key={p.name} className="px-4 py-2.5 text-left font-bold text-slate-800 uppercase tracking-wider">
                        {p.displayName} {p.units ? `(${p.units})` : ""}
                      </th>
                    ))}
                    <th className="px-4 py-2.5 text-left font-bold text-indigo-900 uppercase tracking-wider">
                      {protocol.objective.displayName}
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 bg-white">
                  {paretoData.paretoPoints.map((pt, idx) => (
                    <tr key={idx} className="hover:bg-slate-50 transition-colors">
                      <td className="px-4 py-2 font-bold text-indigo-900">#{pt.Experiment_ID || idx + 1}</td>
                      {protocol.parameters.map((p) => (
                        <td key={p.name} className="px-4 py-2 text-slate-900">
                          {typeof pt[p.name] === "number" ? pt[p.name].toFixed(2) : String(pt[p.name])}
                        </td>
                      ))}
                      <td className="px-4 py-2 font-bold text-slate-900">
                        {typeof pt[protocol.objective.name] === "number"
                          ? pt[protocol.objective.name].toFixed(2)
                          : String(pt[protocol.objective.name])}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Algorithmic Convergence Plot */}
        {data.totalCompleted > 0 && (
          <div className="space-y-3 border-t border-slate-200 pt-6">
            <div className="flex items-center space-x-2 font-mono">
              <TrendingUp className="w-4 h-4 text-slate-800" />
              <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider">Algorithmic Convergence Trajectory</h4>
            </div>
            <div className="border border-slate-300 bg-white overflow-hidden p-2 rounded-xl shadow-xs" style={{ height: "380px" }}>
              <PlotlyChart
                data={convChartData}
                layout={{
                  autosize: true,
                  margin: { l: 50, r: 30, b: 50, t: 20 },
                  paper_bgcolor: "#FFFFFF",
                  plot_bgcolor: "#FFFFFF",
                  xaxis: { title: "Completed Trial Count", dtick: 1 },
                  yaxis: { title: data.objectiveName },
                }}
              />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
