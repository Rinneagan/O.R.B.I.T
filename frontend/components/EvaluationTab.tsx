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
      <div className="bg-white border border-slate-200 rounded-xl p-12 text-center text-slate-500 text-xs font-sans shadow-sm">
        Loading evaluation metrics & Pareto trade-off frontier...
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
      line: { color: "#4f46e5", width: 2.5 },
      marker: { color: "#4338ca", size: 7 },
    },
  ];

  return (
    <div className="space-y-8 font-sans">
      <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-6">
        <h3 className="text-lg font-bold text-slate-900">Campaign Performance & Evaluation</h3>

        {/* Metric Cards */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="bg-slate-50 border border-slate-200 rounded-xl p-5 flex items-center space-x-4">
            <div className="p-3 bg-indigo-50 border border-indigo-100 rounded-xl text-indigo-600">
              <Layers className="w-6 h-6" />
            </div>
            <div>
              <div className="text-xs text-slate-500 font-semibold">Total Completed</div>
              <div className="text-2xl font-bold text-slate-900">{data.totalCompleted}</div>
            </div>
          </div>

          <div className="bg-slate-50 border border-slate-200 rounded-xl p-5 flex items-center space-x-4">
            <div className="p-3 bg-emerald-50 border border-emerald-100 rounded-xl text-emerald-600">
              <Award className="w-6 h-6" />
            </div>
            <div>
              <div className="text-xs text-slate-500 font-semibold">Best Observed ({data.objectiveName})</div>
              <div className="text-2xl font-bold text-slate-900">{data.bestObserved.toFixed(2)}</div>
            </div>
          </div>

          <div className="bg-slate-50 border border-slate-200 rounded-xl p-5 flex items-center space-x-4">
            <div className="p-3 bg-blue-50 border border-blue-100 rounded-xl text-blue-600">
              <Compass className="w-6 h-6" />
            </div>
            <div>
              <div className="text-xs text-slate-500 font-semibold">Pareto Optimal Trials</div>
              <div className="text-2xl font-bold text-slate-900">{paretoData?.paretoCount ?? 1}</div>
            </div>
          </div>
        </div>

        {/* Pareto Frontier Table */}
        {paretoData && paretoData.status === "success" && paretoData.paretoPoints && paretoData.paretoPoints.length > 0 && (
          <div className="space-y-4 border-t border-slate-100 pt-6">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <Compass className="w-4 h-4 text-indigo-600" />
                <h4 className="font-bold text-slate-900 text-sm">Pareto Frontier Non-Dominated Observations</h4>
              </div>
              <span className="text-xs text-slate-500">
                {paretoData.paretoCount} Pareto points of {paretoData.totalCompleted} total
              </span>
            </div>

            <div className="overflow-x-auto border border-slate-200 rounded-xl bg-white shadow-2xs">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="px-4 py-3 text-left font-bold text-slate-700">Trial #</th>
                    {protocol.parameters.map((p) => (
                      <th key={p.name} className="px-4 py-3 text-left font-bold text-slate-700">
                        {p.displayName} {p.units ? `(${p.units})` : ""}
                      </th>
                    ))}
                    <th className="px-4 py-3 text-left font-bold text-indigo-600">
                      {protocol.objective.displayName}
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {paretoData.paretoPoints.map((pt, idx) => (
                    <tr key={idx} className="hover:bg-slate-50/70 transition-colors">
                      <td className="px-4 py-2.5 font-bold text-indigo-600">#{pt.Experiment_ID || idx + 1}</td>
                      {protocol.parameters.map((p) => (
                        <td key={p.name} className="px-4 py-2.5 text-slate-800">
                          {typeof pt[p.name] === "number" ? pt[p.name].toFixed(2) : String(pt[p.name])}
                        </td>
                      ))}
                      <td className="px-4 py-2.5 font-bold text-slate-900">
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
          <div className="space-y-3 border-t border-slate-100 pt-6">
            <div className="flex items-center space-x-2">
              <TrendingUp className="w-4 h-4 text-indigo-600" />
              <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider">Algorithmic Convergence Trajectory</h4>
            </div>
            <div className="border border-slate-200 rounded-xl bg-white overflow-hidden p-2 shadow-2xs" style={{ height: "380px" }}>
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
