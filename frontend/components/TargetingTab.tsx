"use client";

import React, { useState } from "react";
import { ProtocolDetail, RecommendationResponse, fetchRecommendation } from "@/lib/api";
import { Sparkles, ArrowRight, AlertTriangle, Layers, ShieldCheck } from "lucide-react";

interface TargetingTabProps {
  protocol: ProtocolDetail;
  configName: string;
  onFillRecommendation: (rec: Record<string, any>) => void;
  initialBatchSize?: number;
}

export default function TargetingTab({ protocol, configName, onFillRecommendation, initialBatchSize = 1 }: TargetingTabProps) {
  const [recommendation, setRecommendation] = useState<RecommendationResponse | null>(null);
  const [batchSize, setBatchSize] = useState<number>(initialBatchSize);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  React.useEffect(() => {
    if (initialBatchSize) {
      setBatchSize(initialBatchSize);
    }
  }, [initialBatchSize]);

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
      <div className="bg-white border border-slate-300 rounded-2xl p-6 space-y-6 shadow-xs">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-200 pb-4">
          <div>
            <h3 className="text-base font-bold text-slate-900 tracking-tight flex items-center space-x-2">
              <Sparkles className="w-4 h-4 text-indigo-700" />
              <span>Bayesian Experiment Recommendation</span>
            </h3>
            <p className="text-xs text-slate-500 font-mono mt-1">
              Select trial batch size (N) and optimize acquisition points over protocol parameter bounds
            </p>
          </div>

          <div className="flex items-center space-x-3">
            <div className="flex items-center space-x-1.5 bg-slate-50 border border-slate-300 p-1 font-mono text-xs rounded-xl">
              <span className="text-[11px] font-bold text-slate-700 px-2 uppercase tracking-wider flex items-center space-x-1">
                <Layers className="w-3.5 h-3.5 text-slate-600" />
                <span>Batch (N):</span>
              </span>
              {[1, 2, 4, 8].map((n) => (
                <button
                  key={n}
                  onClick={() => setBatchSize(n)}
                  className={`px-2.5 py-1 text-xs font-bold transition-all cursor-pointer rounded-lg ${
                    batchSize === n
                      ? "bg-slate-900 text-white shadow-xs"
                      : "text-slate-700 hover:bg-slate-200/80"
                  }`}
                >
                  {n}
                </button>
              ))}
            </div>

            <button
              onClick={handleRunRecommendation}
              disabled={isLoading}
              className="flex items-center space-x-2 px-5 py-2.5 bg-slate-900 text-white hover:bg-slate-800 text-xs font-bold uppercase tracking-wider border border-slate-900 rounded-xl transition-all cursor-pointer disabled:opacity-50 shadow-xs"
            >
              <Sparkles className="w-3.5 h-3.5 text-amber-400" />
              <span>{isLoading ? "Calculating..." : `Run Optimization (N=${batchSize})`}</span>
            </button>
          </div>
        </div>

        {protocol.constraints && protocol.constraints.length > 0 && (
          <div className="bg-slate-50 border border-slate-300 p-3.5 text-xs text-slate-900 font-mono flex items-start space-x-2.5 rounded-xl">
            <ShieldCheck className="w-4 h-4 text-indigo-700 shrink-0 mt-0.5" />
            <div>
              <span className="font-bold uppercase tracking-wider">Active Constraints ({protocol.constraints.length}): </span>
              <span className="text-slate-800">{protocol.constraints.join(" • ")}</span>
            </div>
          </div>
        )}

        {errorMsg && (
          <div className="p-3.5 bg-red-50 border border-red-300 text-red-800 text-xs font-mono flex items-center space-x-2 rounded-xl">
            <AlertTriangle className="w-4 h-4 text-red-600 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}

        {recommendation ? (
          recommendation.status === "success" && recommendation.recommendation ? (
            <div className="space-y-6 pt-2">
              <div className="flex items-center justify-between bg-slate-50 border border-slate-300 p-4 rounded-xl">
                <div>
                  <h4 className="font-bold text-slate-900 text-sm">
                    {batchSize > 1 ? `Optimal Candidate 1 of ${batchSize} (Kriging Believer Batch)` : "Recommended Candidate"}
                  </h4>
                  <p className="text-xs text-slate-500 font-mono">Decision-theoretic expected improvement maximizing vector</p>
                </div>
                <button
                  onClick={() => onFillRecommendation(recommendation.recommendation!)}
                  className="flex items-center space-x-2 px-4 py-2 bg-white border border-slate-800 text-slate-900 hover:bg-slate-900 hover:text-white text-xs font-bold uppercase tracking-wider transition-all cursor-pointer rounded-lg shadow-xs"
                >
                  <span>Fill Data Entry Form</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>

              {batchSize > 1 && recommendation.batch && (
                <div className="space-y-3">
                  <h4 className="font-bold text-slate-900 text-xs font-mono uppercase tracking-wider flex items-center space-x-2">
                    <Layers className="w-4 h-4 text-indigo-700" />
                    <span>Parallel Trial Batch ({recommendation.batch.length} Non-Redundant Candidates)</span>
                  </h4>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {recommendation.batch.map((cand) => (
                      <div
                        key={cand.candidateIndex}
                        className="bg-white border border-slate-300 p-4 space-y-3 rounded-xl hover:border-slate-400 transition-all shadow-xs"
                      >
                        <div className="flex items-center justify-between border-b border-slate-200 pb-2">
                          <span className="text-xs font-mono font-bold text-slate-900 bg-slate-100 px-2 py-0.5 border border-slate-300 rounded-md">
                            Candidate #{cand.candidateIndex}
                          </span>
                          <span className="text-xs font-mono text-slate-700">
                            Predicted Mean: {cand.prediction.mean.toFixed(2)}
                          </span>
                        </div>
                        <div className="grid grid-cols-2 gap-2 text-xs font-mono">
                          {protocol.parameters.map((p) => (
                            <div key={p.name} className="bg-slate-50 p-2 border border-slate-200 rounded-lg">
                              <span className="text-slate-500 block text-[10px] uppercase">{p.displayName}</span>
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
                    <div key={p.name} className="bg-slate-50 border border-slate-300 p-4 rounded-xl">
                      <div className="text-xs text-slate-500 font-mono uppercase tracking-wider">{p.displayName}</div>
                      <div className="text-2xl font-bold text-slate-900 mt-1 font-mono">{valStr}</div>
                    </div>
                  );
                })}

                <div className="bg-slate-50 border border-slate-300 p-4 rounded-xl">
                  <div className="text-xs text-indigo-700 font-mono uppercase tracking-wider">Acquisition Value</div>
                  <div className="text-2xl font-bold text-indigo-900 mt-1 font-mono">
                    {recommendation.acquisition?.value.toFixed(3) ?? "0.000"}
                  </div>
                </div>
              </div>

              <div className="border-t border-slate-200 pt-4 space-y-2">
                <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider font-mono">Decision Rationale</h4>
                <p className="text-xs text-slate-800 bg-slate-50 border border-slate-300 p-3 font-mono rounded-xl">
                  {recommendation.rationale}
                </p>
              </div>
            </div>
          ) : (
            <div className="p-8 text-center bg-slate-50 border border-slate-300 rounded-xl space-y-2">
              <AlertTriangle className="w-6 h-6 text-amber-600 mx-auto" />
              <h4 className="text-xs font-mono font-bold text-slate-900 uppercase tracking-wider">Insufficient Completed Observations</h4>
              <p className="text-xs text-slate-600 font-mono max-w-md mx-auto">
                {recommendation.message || "Log at least 2 completed experiments to fit the Gaussian Process surrogate model."}
              </p>
            </div>
          )
        ) : (
          <div className="p-8 text-center bg-slate-50 border border-slate-300 text-xs font-mono text-slate-600 rounded-xl">
            Click <span className="font-bold text-slate-900">"RUN OPTIMIZATION"</span> above to calculate optimal trial parameters.
          </div>
        )}
      </div>
    </div>
  );
}
