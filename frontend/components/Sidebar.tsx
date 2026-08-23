"use client";

import React, { useState } from "react";
import { ProtocolSummary, createProtocol, deleteProtocol } from "@/lib/api";
import { Plus, Trash2, X, ChevronRight, Check } from "lucide-react";

interface SidebarProps {
  protocols: ProtocolSummary[];
  activeConfig: string | null;
  onSelectProtocol: (configName: string) => void;
  onRefreshProtocols: () => void;
  isOpen: boolean;
  onClose: () => void;
}

export default function Sidebar({
  protocols,
  activeConfig,
  onSelectProtocol,
  onRefreshProtocols,
  isOpen,
  onClose,
}: SidebarProps) {
  const [showBuilder, setShowBuilder] = useState(false);
  const [protoName, setProtoName] = useState("malaria_drug_strength");
  const [objName, setObjName] = useState("Strength");
  const [objDirection, setObjDirection] = useState<"maximize" | "minimize">("maximize");
  const [noiseModel, setNoiseModel] = useState("gaussian");
  const [derivedExpr, setDerivedExpr] = useState("");
  const [derivedInputs, setDerivedInputs] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [parameters, setParameters] = useState([
    { name: "Temperature", type: "continuous", minBound: 35, maxBound: 42, categories: "", units: "C" },
    { name: "pH", type: "continuous", minBound: 0, maxBound: 14, categories: "", units: "" },
    { name: "Drug_Type", type: "categorical", minBound: 0, maxBound: 0, categories: "A,B,C", units: "" },
  ]);

  const handleAddParameter = () => {
    setParameters([
      ...parameters,
      { name: `Param_${parameters.length + 1}`, type: "continuous", minBound: 0, maxBound: 100, categories: "", units: "" },
    ]);
  };

  const handleRemoveParameter = (index: number) => {
    setParameters(parameters.filter((_, i) => i !== index));
  };

  const handleParamChange = (index: number, key: string, value: any) => {
    const updated = [...parameters];
    (updated[index] as any)[key] = value;
    setParameters(updated);
  };

  const handleCreateProtocol = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg("");
    setIsSubmitting(true);

    try {
      const parsedParams = parameters.map((p) => {
        const item: any = { name: p.name.trim(), type: p.type };
        if (p.type === "continuous" || p.type === "integer") {
          item.bounds = [Number(p.minBound), Number(p.maxBound)];
        } else if (p.type === "categorical") {
          item.categories = p.categories.split(",").map((c) => c.trim()).filter(Boolean);
        }
        if (p.units?.trim()) item.units = p.units.trim();
        return item;
      });

      let derived = undefined;
      if (derivedExpr.trim() && derivedInputs.trim()) {
        derived = {
          expression: derivedExpr.trim(),
          inputs: derivedInputs.split(",").map((i) => i.trim()).filter(Boolean),
        };
      }

      const payload = {
        name: protoName.trim(),
        parameters: parsedParams,
        objective: {
          name: objName.trim(),
          direction: objDirection,
          derived_from: derived,
        },
        noise_model: noiseModel,
      };

      const res = await createProtocol(payload);
      setShowBuilder(false);
      onRefreshProtocols();
      onSelectProtocol(res.filename);
    } catch (err: any) {
      setErrorMsg(err.message || "Error creating protocol");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDelete = async (filename: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (confirm(`Delete protocol '${filename}'?`)) {
      await deleteProtocol(filename);
      onRefreshProtocols();
    }
  };

  if (!isOpen) return null;

  return (
    <aside className="w-80 bg-slate-50 border-r border-slate-200 h-[calc(100vh-57px)] sticky top-[57px] flex flex-col z-20">
      <div className="p-4 border-b border-slate-200 flex items-center justify-between">
        <h3 className="font-semibold text-slate-800 text-sm tracking-tight">Protocols</h3>
        <button
          onClick={() => setShowBuilder(!showBuilder)}
          className="text-xs bg-slate-900 text-white hover:bg-slate-800 px-3 py-1.5 rounded flex items-center space-x-1 font-medium transition-colors cursor-pointer"
        >
          <Plus className="w-3.5 h-3.5" />
          <span>New protocol</span>
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-3 space-y-1">
        {protocols.map((proto) => {
          const isActive = proto.filename === activeConfig;
          return (
            <div
              key={proto.filename}
              onClick={() => onSelectProtocol(proto.filename)}
              className={`group flex items-center justify-between px-3 py-2.5 rounded text-sm transition-all cursor-pointer ${
                isActive
                  ? "bg-white border border-slate-300 shadow-xs text-slate-900 font-medium"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              <div className="flex items-center space-x-2 truncate">
                <ChevronRight className={`w-3.5 h-3.5 ${isActive ? "text-slate-900" : "text-slate-400 group-hover:text-slate-600"}`} />
                <span className="truncate">{proto.name}</span>
              </div>
              <button
                onClick={(e) => handleDelete(proto.filename, e)}
                className="opacity-0 group-hover:opacity-100 text-slate-400 hover:text-red-600 p-1 rounded transition-all"
                title="Delete Protocol"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          );
        })}
      </div>

      {/* Builder Modal */}
      {showBuilder && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center z-50 p-4">
          <div className="bg-white border border-slate-200 rounded-lg shadow-xl w-full max-w-2xl max-h-[90vh] overflow-y-auto p-6">
            <div className="flex items-center justify-between border-b border-slate-200 pb-4 mb-4">
              <h3 className="font-semibold text-lg text-slate-900">Create New Protocol</h3>
              <button onClick={() => setShowBuilder(false)} className="text-slate-400 hover:text-slate-600 p-1">
                <X className="w-5 h-5" />
              </button>
            </div>

            {errorMsg && (
              <div className="bg-red-50 border border-red-200 text-red-700 text-xs p-3 rounded mb-4">
                {errorMsg}
              </div>
            )}

            <form onSubmit={handleCreateProtocol} className="space-y-5">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Protocol Name</label>
                <input
                  type="text"
                  value={protoName}
                  onChange={(e) => setProtoName(e.target.value)}
                  className="w-full text-sm border border-slate-300 rounded px-3 py-2 focus:ring-2 focus:ring-slate-400 focus:outline-hidden"
                  required
                />
              </div>

              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="block text-xs font-semibold text-slate-700">Parameters</label>
                  <button
                    type="button"
                    onClick={handleAddParameter}
                    className="text-xs text-blue-600 hover:text-blue-800 font-medium flex items-center space-x-1"
                  >
                    <Plus className="w-3 h-3" />
                    <span>Add Parameter</span>
                  </button>
                </div>

                <div className="space-y-3">
                  {parameters.map((p, idx) => (
                    <div key={idx} className="flex items-center space-x-2 bg-slate-50 p-2.5 border border-slate-200 rounded text-xs">
                      <input
                        type="text"
                        placeholder="Name"
                        value={p.name}
                        onChange={(e) => handleParamChange(idx, "name", e.target.value)}
                        className="w-1/4 border border-slate-300 rounded px-2 py-1 bg-white"
                        required
                      />
                      <select
                        value={p.type}
                        onChange={(e) => handleParamChange(idx, "type", e.target.value)}
                        className="w-1/4 border border-slate-300 rounded px-2 py-1 bg-white"
                      >
                        <option value="continuous">Continuous</option>
                        <option value="integer">Integer</option>
                        <option value="categorical">Categorical</option>
                      </select>

                      {p.type !== "categorical" ? (
                        <>
                          <input
                            type="number"
                            placeholder="Min"
                            value={p.minBound}
                            onChange={(e) => handleParamChange(idx, "minBound", e.target.value)}
                            className="w-1/6 border border-slate-300 rounded px-2 py-1 bg-white"
                          />
                          <input
                            type="number"
                            placeholder="Max"
                            value={p.maxBound}
                            onChange={(e) => handleParamChange(idx, "maxBound", e.target.value)}
                            className="w-1/6 border border-slate-300 rounded px-2 py-1 bg-white"
                          />
                        </>
                      ) : (
                        <input
                          type="text"
                          placeholder="A,B,C"
                          value={p.categories}
                          onChange={(e) => handleParamChange(idx, "categories", e.target.value)}
                          className="w-1/3 border border-slate-300 rounded px-2 py-1 bg-white"
                        />
                      )}

                      <input
                        type="text"
                        placeholder="Units"
                        value={p.units}
                        onChange={(e) => handleParamChange(idx, "units", e.target.value)}
                        className="w-1/6 border border-slate-300 rounded px-2 py-1 bg-white"
                      />

                      <button
                        type="button"
                        onClick={() => handleRemoveParameter(idx)}
                        className="text-slate-400 hover:text-red-600 p-1"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Objective Name</label>
                  <input
                    type="text"
                    value={objName}
                    onChange={(e) => setObjName(e.target.value)}
                    className="w-full text-sm border border-slate-300 rounded px-3 py-1.5 bg-white"
                    required
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Direction</label>
                  <select
                    value={objDirection}
                    onChange={(e) => setObjDirection(e.target.value as any)}
                    className="w-full text-sm border border-slate-300 rounded px-3 py-1.5 bg-white"
                  >
                    <option value="maximize">Maximize</option>
                    <option value="minimize">Minimize</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Noise Model</label>
                  <select
                    value={noiseModel}
                    onChange={(e) => setNoiseModel(e.target.value)}
                    className="w-full text-sm border border-slate-300 rounded px-3 py-1.5 bg-white"
                  >
                    <option value="gaussian">Gaussian</option>
                    <option value="heteroscedastic">Heteroscedastic</option>
                  </select>
                </div>
              </div>

              <div className="bg-slate-50 border border-slate-200 p-3 rounded space-y-2">
                <label className="block text-xs font-semibold text-slate-700">Derived Calculation (Optional)</label>
                <input
                  type="text"
                  placeholder="Expression (e.g. (Initial - Final)/Initial * 100)"
                  value={derivedExpr}
                  onChange={(e) => setDerivedExpr(e.target.value)}
                  className="w-full text-xs border border-slate-300 rounded px-3 py-1.5 bg-white"
                />
                <input
                  type="text"
                  placeholder="Inputs comma-sep (e.g. Initial, Final)"
                  value={derivedInputs}
                  onChange={(e) => setDerivedInputs(e.target.value)}
                  className="w-full text-xs border border-slate-300 rounded px-3 py-1.5 bg-white"
                />
              </div>

              <div className="flex justify-end space-x-2 pt-2 border-t border-slate-200">
                <button
                  type="button"
                  onClick={() => setShowBuilder(false)}
                  className="px-4 py-2 text-xs text-slate-600 hover:text-slate-800 border border-slate-300 rounded"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="px-4 py-2 text-xs bg-slate-900 text-white hover:bg-slate-800 rounded font-medium disabled:opacity-50"
                >
                  {isSubmitting ? "Creating..." : "Save Protocol"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </aside>
  );
}
