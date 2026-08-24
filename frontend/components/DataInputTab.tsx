"use client";

import React, { useState, useEffect } from "react";
import { ProtocolDetail, logExperiment } from "@/lib/api";
import { Lock, Unlock, Check, AlertCircle, Database } from "lucide-react";

interface DataInputTabProps {
  protocol: ProtocolDetail;
  configName: string;
  onRefresh: () => void;
  fillData?: Record<string, any> | null;
}

export default function DataInputTab({ protocol, configName, onRefresh, fillData }: DataInputTabProps) {
  const [formData, setFormData] = useState<Record<string, any>>({});
  const [status, setStatus] = useState("Completed");
  const [operator, setOperator] = useState("");
  const [notes, setNotes] = useState("");
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isEditUnlocked, setIsEditUnlocked] = useState(false);

  useEffect(() => {
    const defaults: Record<string, any> = {};
    protocol.parameters.forEach((p) => {
      if (fillData && fillData[p.name] !== undefined) {
        defaults[p.name] = fillData[p.name];
      } else if (p.type === "categorical" && p.categories?.length) {
        defaults[p.name] = p.categories[0];
      } else if (p.bounds) {
        defaults[p.name] = p.bounds[0];
      } else {
        defaults[p.name] = 0;
      }
    });

    if (protocol.objective.derivedFrom) {
      protocol.objective.derivedFrom.inputs.forEach((inp) => {
        if (!defaults[inp]) defaults[inp] = 0;
      });
    } else {
      defaults[protocol.objective.name] = 0;
    }

    setFormData(defaults);
  }, [protocol, fillData]);

  const handleChange = (key: string, value: any) => {
    setFormData((prev) => ({ ...prev, [key]: value }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage(null);
    setIsSubmitting(true);

    try {
      const payload = {
        ...formData,
        Status: status,
        Operator: operator,
        Notes: notes,
      };

      const res = await logExperiment(configName, payload);
      setMessage({ type: "success", text: res.message });
      onRefresh();
    } catch (err: any) {
      setMessage({ type: "error", text: err.message || "Failed to log observation" });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-6 font-sans">
      <div className="bg-white border border-slate-300 rounded-2xl p-6 space-y-6 shadow-xs">
        <h3 className="text-base font-bold text-slate-900 border-b border-slate-200 pb-3 flex items-center space-x-2">
          <Database className="w-4 h-4 text-indigo-700" />
          <span>Experimental Observation Data Entry</span>
        </h3>

        {message && (
          <div
            className={`p-3.5 text-xs font-mono flex items-center space-x-2 border rounded-xl ${
              message.type === "success"
                ? "bg-emerald-50 border-emerald-300 text-emerald-900"
                : "bg-red-50 border-red-300 text-red-900"
            }`}
          >
            {message.type === "success" ? (
              <Check className="w-4 h-4 text-emerald-700 shrink-0" />
            ) : (
              <AlertCircle className="w-4 h-4 text-red-700 shrink-0" />
            )}
            <span>{message.text}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="space-y-4">
              <h4 className="text-xs font-mono font-bold text-slate-500 uppercase tracking-wider">Protocol Parameters</h4>
              {protocol.parameters.map((p) => (
                <div key={p.name} className="space-y-1">
                  <label className="block text-xs font-mono font-bold text-slate-800 uppercase tracking-wider">
                    {p.displayName} {p.units && <span className="text-slate-500 font-normal">({p.units})</span>}
                  </label>
                  {p.type === "categorical" ? (
                    <select
                      value={formData[p.name] ?? p.categories?.[0]}
                      onChange={(e) => handleChange(p.name, e.target.value)}
                      className="w-full text-xs font-mono border border-slate-300 rounded-lg px-3 py-2 bg-white focus:border-slate-900 focus:outline-hidden"
                    >
                      {p.categories?.map((cat) => (
                        <option key={cat} value={cat}>
                          {cat}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <input
                      type="number"
                      step="any"
                      min={p.bounds?.[0]}
                      max={p.bounds?.[1]}
                      value={formData[p.name] ?? ""}
                      onChange={(e) => handleChange(p.name, parseFloat(e.target.value))}
                      className="w-full text-xs font-mono border border-slate-300 rounded-lg px-3 py-2 bg-white focus:border-slate-900 focus:outline-hidden"
                      required
                    />
                  )}
                </div>
              ))}

              <div className="space-y-1">
                <label className="block text-xs font-mono font-bold text-slate-800 uppercase tracking-wider">Execution Status</label>
                <select
                  value={status}
                  onChange={(e) => setStatus(e.target.value)}
                  className="w-full text-xs font-mono border border-slate-300 rounded-lg px-3 py-2 bg-white focus:border-slate-900 focus:outline-hidden"
                >
                  <option value="Planned">Planned</option>
                  <option value="Completed">Completed</option>
                  <option value="Failed">Failed</option>
                  <option value="Excluded">Excluded</option>
                </select>
              </div>
            </div>

            <div className="space-y-4">
              <h4 className="text-xs font-mono font-bold text-slate-500 uppercase tracking-wider">Objective Raw Inputs</h4>
              {protocol.objective.derivedFrom ? (
                protocol.objective.derivedFrom.inputs.map((inp) => (
                  <div key={inp} className="space-y-1">
                    <label className="block text-xs font-mono font-bold text-slate-800 uppercase tracking-wider">{inp.replace("_", " ")}</label>
                    <input
                      type="number"
                      step="any"
                      value={formData[inp] ?? ""}
                      onChange={(e) => handleChange(inp, parseFloat(e.target.value))}
                      className="w-full text-xs font-mono border border-slate-300 rounded-lg px-3 py-2 bg-white focus:border-slate-900 focus:outline-hidden"
                      required
                    />
                  </div>
                ))
              ) : (
                <div className="space-y-1">
                  <label className="block text-xs font-mono font-bold text-slate-800 uppercase tracking-wider">Observed {protocol.objective.displayName}</label>
                  <input
                    type="number"
                    step="any"
                    value={formData[protocol.objective.name] ?? ""}
                    onChange={(e) => handleChange(protocol.objective.name, parseFloat(e.target.value))}
                    className="w-full text-xs font-mono border border-slate-300 rounded-lg px-3 py-2 bg-white focus:border-slate-900 focus:outline-hidden"
                    required
                  />
                </div>
              )}

              <div className="space-y-1">
                <label className="block text-xs font-mono font-bold text-slate-800 uppercase tracking-wider">Operator Initials</label>
                <input
                  type="text"
                  placeholder="e.g. E.K."
                  value={operator}
                  onChange={(e) => setOperator(e.target.value)}
                  className="w-full text-xs font-mono border border-slate-300 rounded-lg px-3 py-2 bg-white focus:border-slate-900 focus:outline-hidden"
                />
              </div>

              <div className="space-y-1">
                <label className="block text-xs font-mono font-bold text-slate-800 uppercase tracking-wider">Audit & Calibration Notes</label>
                <textarea
                  rows={2}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="w-full text-xs font-mono border border-slate-300 rounded-lg px-3 py-2 bg-white focus:border-slate-900 focus:outline-hidden"
                />
              </div>
            </div>
          </div>

          <div className="pt-2">
            <button
              type="submit"
              disabled={isSubmitting}
              className="px-6 py-2.5 bg-slate-900 text-white hover:bg-slate-800 text-xs font-bold uppercase tracking-wider border border-slate-900 rounded-xl transition-all cursor-pointer disabled:opacity-50 font-mono shadow-xs"
            >
              {isSubmitting ? "Logging Observation..." : "Log Trial Observation"}
            </button>
          </div>
        </form>
      </div>

      {/* Observation Table */}
      <div className="bg-white border border-slate-300 rounded-2xl p-6 space-y-4 shadow-xs">
        <div className="flex items-center justify-between border-b border-slate-200 pb-3">
          <h3 className="text-base font-bold text-slate-900">Observation Provenance Ledger</h3>
          <button
            onClick={() => setIsEditUnlocked(!isEditUnlocked)}
            className={`flex items-center space-x-1.5 px-3 py-1 text-xs font-mono font-bold uppercase tracking-wider border rounded-lg transition-all ${
              isEditUnlocked
                ? "bg-amber-50 border-amber-300 text-amber-900"
                : "bg-slate-50 border-slate-300 text-slate-700 hover:bg-slate-100"
            }`}
          >
            {isEditUnlocked ? <Unlock className="w-3.5 h-3.5 text-amber-700" /> : <Lock className="w-3.5 h-3.5 text-slate-600" />}
            <span>{isEditUnlocked ? "Ledger Unlocked" : "Ledger Locked"}</span>
          </button>
        </div>

        <div className="overflow-x-auto border border-slate-300 bg-white rounded-xl">
          <table className="w-full text-xs text-left text-slate-900 font-mono border-collapse">
            <thead className="bg-slate-100 border-b border-slate-300 text-slate-800 uppercase tracking-wider font-bold">
              <tr>
                {protocol.columnDisplayNames.map((col) => (
                  <th key={col} className="px-3.5 py-2.5 border-r border-slate-300 last:border-0 whitespace-nowrap">
                    {col}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {protocol.log.length === 0 ? (
                <tr>
                  <td colSpan={protocol.columnDisplayNames.length} className="px-4 py-8 text-center text-slate-500 italic">
                    No experiments logged yet. Use the form above to record measurements.
                  </td>
                </tr>
              ) : (
                protocol.log.map((row, rIdx) => (
                  <tr key={rIdx} className="hover:bg-slate-50 transition-colors">
                    {protocol.columns.map((colKey) => {
                      const val = row[colKey];
                      const valStr = val === null || val === undefined ? "" : typeof val === "number" ? val.toFixed(2) : String(val);
                      return (
                        <td key={colKey} className="px-3.5 py-2 border-r border-slate-200 last:border-0 whitespace-nowrap">
                          {colKey === "Status" ? (
                            <span
                              className={`inline-block px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider border rounded-full ${
                                val === "Completed"
                                  ? "bg-emerald-50 text-emerald-800 border-emerald-300"
                                  : val === "Failed"
                                  ? "bg-red-50 text-red-800 border-red-300"
                                  : "bg-slate-100 text-slate-700 border-slate-300"
                              }`}
                            >
                              {val}
                            </span>
                          ) : (
                            valStr
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
