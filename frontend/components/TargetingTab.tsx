"use client";

import React, { useState } from "react";
import { ProtocolDetail, RecommendationResponse, fetchRecommendation } from "@/lib/api";
import { Sparkles, ArrowRight, AlertTriangle, Layers, ShieldCheck } from "lucide-react";

interface TargetingTabProps {
  protocol: ProtocolDetail;
  configName: string;
  onFillRecommendation: (rec: Record<string, any>) => void;
}

export default function TargetingTab({ protocol, configName, onFillRecommendation }: TargetingTabProps) {
  const [recommendation, setRecommendation] = useState<RecommendationResponse | null>(null);
  const [batchSize, setBatchSize] = useState<number>(1);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  const handleRunRecommendation = async () => {
    setIsLoading(true);
    setErrorMsg("");
    try {
      const res = await fetchRecommendation(configName, batchSize);
      setRecommendation(res);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to calculate recommendation");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="space-y-6 font-sans">
      <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-6">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-100 pb-4">
          <div>
            <h3 className="text-lg font-bold text-slate-900 tracking-tight flex items-center space-x-2">
              <Sparkles className="w-5 h-5 text-indigo-600" />
              <span>Experiment Recommendations</span>
            </h3>
            <p className="text-xs text-slate-500 mt-1">
              Select trial batch size and calculate Bayesian acquisition points
            </p>
          </div>

          <div className="flex items-center space-x-3">
            <div className="flex items-center space-x-1.5 bg-slate-50 border border-slate-200 p-1 rounded-lg">
              <span className="text-xs font-semibold text-slate-600 px-2 flex items-center space-x-1">
                <Layers className="w-3.5 h-3.5 text-slate-500" />
                <span>Batch ($N$):</span>
              </span>
              {[1, 2, 4, 8].map((n) => (
                <button
                  key={n}
                  onClick={() => setBatchSize(n)}
                  className={`px-3 py-1 text-xs font-bold rounded-md transition-all cursor-pointer ${
                    batchSize === n
                      ? "bg-indigo-600 text-white shadow-xs"
                      : "text-slate-600 hover:bg-slate-200/60"
                  }`}
                >
                  {n}
                </button>
              ))}
            </div>

            <button
              onClick={handleRunRecommendation}
              disabled={isLoading}
              className="flex items-center space-x-2 px-5 py-2.5 bg-indigo-600 text-white hover:bg-indigo-700 rounded-lg text-xs font-semibold shadow-sm transition-all cursor-pointer disabled:opacity-50"
            >
              <Sparkles className="w-4 h-4 text-indigo-200" />
              <span>{isLoading ? "Calculating Batch..." : `Run Batch Optimization (${batchSize})`}</span>
            </button>
          </div>
        </div>

        {protocol.constraints && protocol.constraints.length > 0 && (
          <div className="bg-indigo-50/60 border border-indigo-100 rounded-lg p-3.5 text-xs text-indigo-900 flex items-start space-x-2.5">
            <ShieldCheck className="w-4 h-4 text-indigo-600 shrink-0 mt-0.5" />
            <div>
              <span className="font-bold">Active Inter-Variable Constraints ({protocol.constraints.length}): </span>
              <span className="text-indigo-700">{protocol.constraints.join(" • ")}</span>
            </div>
          </div>
        )}

        {errorMsg && (
          <div className="p-3.5 bg-red-50 border border-red-200 text-red-700 text-xs rounded-lg flex items-center space-x-2">
            <AlertTriangle className="w-4 h-4 text-red-600 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}

        {recommendation ? (
          recommendation.status === "success" && recommendation.recommendation ? (
            <div className="space-y-6 pt-2">
              <div className="flex items-center justify-between bg-slate-50 border border-slate-200 rounded-xl p-4">
                <div>
                  <h4 className="font-semibold text-slate-900 text-sm">
                    {batchSize > 1 ? `Top Candidate 1 of ${batchSize} (Batch BO)` : "Recommended Candidate"}
                  </h4>
                  <p className="text-xs text-slate-500">Calculated using Kriging Believer multi-trial acquisition</p>
                </div>
                <button
                  onClick={() => onFillRecommendation(recommendation.recommendation!)}
                  className="flex items-center space-x-1.5 px-4 py-2 bg-white border border-slate-300 text-slate-900 hover:border-indigo-600 hover:text-indigo-600 rounded-lg text-xs font-bold transition-all shadow-2xs cursor-pointer"
                >
                  <span>Fill Form with Recommendation</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>

              {batchSize > 1 && recommendation.batch && (
                <div className="space-y-4">
                  <h4 className="font-bold text-slate-900 text-sm tracking-tight flex items-center space-x-2">
                    <Layers className="w-4 h-4 text-indigo-600" />
                    <span>Parallel Trial Batch ({recommendation.batch.length} Candidates)</span>
                  </h4>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {recommendation.batch.map((cand) => (
                      <div
                        key={cand.candidateIndex}
                        className="bg-white border border-slate-200 rounded-xl p-4 shadow-2xs space-y-3 hover:border-indigo-300 transition-all"
                      >
                        <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                          <span className="text-xs font-bold text-indigo-600 bg-indigo-50 px-2.5 py-1 rounded-md">
                            Candidate #{cand.candidateIndex}
                          </span>
                          <span className="text-xs font-semibold text-slate-600">
                            Mean: {cand.prediction.mean.toFixed(2)}
                          </span>
                        </div>
                        <div className="grid grid-cols-2 gap-2 text-xs">
                          {protocol.parameters.map((p) => (
                            <div key={p.name} className="bg-slate-50 p-2 rounded-lg border border-slate-100">
                              <span className="text-slate-500 block text-[10px]">{p.displayName}</span>
                              <span className="font-bold text-slate-900">
                                {typeof cand.recommendation[p.name] === "number"
                                  ? cand.recommendation[p.name].toFixed(2)
                                  : String(cand.recommendation[p.name])}
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
                {protocol.parameters.map((p) => {
                  const val = recommendation.recommendation![p.name];
                  const valStr = typeof val === "number" ? val.toFixed(2) : String(val);
                  return (
                    <div key={p.name} className="bg-slate-50 border border-slate-200 rounded-xl p-4 shadow-2xs">
                      <div className="text-xs text-slate-500 font-semibold">{p.displayName}</div>
                      <div className="text-xl font-bold text-slate-900 mt-1">{valStr}</div>
                    </div>
                  );
                })}

                <div className="bg-indigo-50/50 border border-indigo-100 rounded-xl p-4 shadow-2xs">
                  <div className="text-xs text-indigo-700 font-semibold">Acquisition Value</div>
                  <div className="text-xl font-bold text-indigo-900 mt-1">
                    {recommendation.acquisition?.value.toFixed(3) ?? "0.000"}
                  </div>
                </div>
              </div>

              <div className="border-t border-slate-100 pt-4 space-y-2">
                <h4 className="font-bold text-slate-900 text-sm">Decision Rationale</h4>
                <p className="text-xs text-slate-600 bg-slate-50 border border-slate-200 rounded-lg p-3">
                  {recommendation.rationale}
                </p>
              </div>
            </div>
          ) : (
            <div className="p-8 text-center bg-slate-50 border border-slate-200 rounded-xl space-y-2">
              <AlertTriangle className="w-8 h-8 text-amber-500 mx-auto" />
              <h4 className="text-sm font-semibold text-slate-800">Insufficient Data for Bayesian Optimization</h4>
              <p className="text-xs text-slate-500 max-w-md mx-auto">
                {recommendation.message || "Log at least 2 observations to initialize Gaussian Process surrogate."}
              </p>
            </div>
          )
        ) : (
          <div className="p-8 text-center bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-500">
            Click <span className="font-semibold text-slate-800">"Run Batch Optimization"</span> above to calculate optimal trial parameters.
          </div>
        )}
      </div>
    </div>
  );
}
