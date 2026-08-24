"use client";

import React, { useState } from "react";
import { ProtocolSummary, ProtocolDetail, createProtocol, deleteProtocol } from "@/lib/api";
import { Plus, Trash2, X, ChevronRight, FlaskConical, Variable, Database, Shield } from "lucide-react";

interface SidebarProps {
  protocols: ProtocolSummary[];
  activeConfig: string | null;
  protocolDetail?: ProtocolDetail | null;
  onSelectProtocol: (configName: string) => void;
  onRefreshProtocols: () => void;
  isOpen: boolean;
  onClose: () => void;
  isBuilderOpen?: boolean;
  onToggleBuilder?: (open: boolean) => void;
}

export default function Sidebar({
  protocols,
  activeConfig,
  protocolDetail,
  onSelectProtocol,
  onRefreshProtocols,
  isOpen,
  isBuilderOpen,
  onToggleBuilder,
}: SidebarProps) {
  const [internalShowBuilder, setInternalShowBuilder] = useState(false);
  const showBuilder = isBuilderOpen !== undefined ? isBuilderOpen : internalShowBuilder;
  const setShowBuilder = (val: boolean) => {
    if (onToggleBuilder) onToggleBuilder(val);
    setInternalShowBuilder(val);
  };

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
    <aside className="w-72 bg-slate-50 border-r border-slate-300 h-[calc(100vh-49px)] sticky top-[49px] flex flex-col z-20 font-sans select-none">
      {/* Current Directory / Protocols */}
      <div className="p-2.5 border-b border-slate-300 flex items-center justify-between font-mono bg-slate-100">
        <div className="flex items-center space-x-1.5">
          <Database className="w-3.5 h-3.5 text-indigo-700" />
          <h3 className="font-bold text-slate-900 text-[11px] uppercase tracking-wider">Protocol Directory</h3>
        </div>
        <button
          onClick={() => setShowBuilder(!showBuilder)}
          className="text-[10px] bg-slate-900 text-white hover:bg-slate-800 px-2 py-0.5 rounded-xs flex items-center space-x-1 font-bold uppercase tracking-wider transition-colors cursor-pointer border border-slate-900"
        >
          <Plus className="w-3 h-3" />
          <span>New Spec</span>
        </button>
      </div>

      <div className="max-h-44 overflow-y-auto p-1.5 space-y-1 font-mono text-xs border-b border-slate-300 bg-white">
        {protocols.map((proto) => {
          const isActive = proto.filename === activeConfig;
          return (
            <div
              key={proto.filename}
              onClick={() => onSelectProtocol(proto.filename)}
              className={`group flex items-center justify-between px-2.5 py-1.5 rounded-xs transition-colors cursor-pointer border text-[11px] ${
                isActive
                  ? "bg-slate-100 border-slate-900 text-slate-900 font-bold border-l-3 border-l-indigo-700"
                  : "bg-white border-slate-200 text-slate-700 hover:bg-slate-50 hover:text-slate-900"
              }`}
            >
              <div className="flex items-center space-x-1.5 truncate">
                <ChevronRight className={`w-3.5 h-3.5 shrink-0 ${isActive ? "text-indigo-700" : "text-slate-400 group-hover:text-slate-600"}`} />
                <span className="truncate">{proto.name}</span>
              </div>
              <button
                onClick={(e) => handleDelete(proto.filename, e)}
                className="opacity-0 group-hover:opacity-100 text-slate-400 hover:text-red-700 p-0.5 transition-opacity"
                title="Delete Protocol"
              >
                <Trash2 className="w-3 h-3" />
              </button>
            </div>
          );
        })}
      </div>

      {/* MATLAB Workspace Variables Inspector */}
      <div className="flex-1 flex flex-col min-h-0 bg-white">
        <div className="p-2.5 border-b border-slate-300 bg-slate-100 flex items-center justify-between font-mono text-[11px]">
          <div className="flex items-center space-x-1.5">
            <Variable className="w-3.5 h-3.5 text-indigo-700" />
            <h3 className="font-bold text-slate-900 uppercase tracking-wider">Workspace Inspector</h3>
          </div>
          <span className="text-[10px] text-slate-600 font-bold uppercase">
            {protocolDetail?.parameters.length || 0} Dimensions
          </span>
        </div>

        <div className="flex-1 overflow-y-auto p-2 space-y-2 font-mono text-[11px]">
          {protocolDetail ? (
            <>
              {/* Objective Variable */}
              <div className="bg-slate-50 border border-slate-300 rounded-xs p-2 space-y-1">
                <div className="flex items-center justify-between text-slate-900 font-bold">
                  <span className="flex items-center space-x-1.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-indigo-700 inline-block"></span>
                    <span>{protocolDetail.objective.displayName}</span>
                  </span>
                  <span className="text-[9px] uppercase bg-slate-200 text-slate-800 px-1 py-0.2 rounded-xs font-bold border border-slate-300">
                    {protocolDetail.objective.direction}
                  </span>
                </div>
                <div className="text-[10px] text-slate-500 font-sans">
                  Optimization Target Objective
                </div>
              </div>

              {/* Parameter Variables */}
              <div className="space-y-1.5">
                <div className="text-[10px] font-bold text-slate-500 uppercase tracking-wider px-0.5">
                  Parameters ({protocolDetail.parameters.length})
                </div>
                {protocolDetail.parameters.map((param) => (
                  <div key={param.name} className="bg-slate-50 border border-slate-300 rounded-xs p-2 space-y-1">
                    <div className="flex items-center justify-between text-slate-900 font-bold">
                      <span className="truncate">{param.displayName}</span>
                      <span className="text-[9px] uppercase font-mono text-slate-600 bg-slate-200/80 px-1 py-0.5 rounded-xs border border-slate-300">
                        {param.type}
                      </span>
                    </div>

                    <div className="flex items-center justify-between text-[10px] text-slate-700">
                      <span>
                        Bounds:{" "}
                        <strong className="text-slate-900">
                          {param.type === "categorical"
                            ? param.categories?.join(", ")
                            : param.bounds
                            ? `[${param.bounds[0]}, ${param.bounds[1]}]`
                            : "N/A"}
                        </strong>
                      </span>
                      {param.units && (
                        <span className="text-slate-500 font-sans">({param.units})</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>

              {/* Constraints Info */}
              {protocolDetail.constraints && protocolDetail.constraints.length > 0 && (
                <div className="bg-slate-50 border border-slate-300 rounded-xs p-2 space-y-1 text-[10px] font-mono">
                  <div className="flex items-center space-x-1 text-slate-900 font-bold">
                    <Shield className="w-3 h-3 text-indigo-700" />
                    <span>Active Constraints ({protocolDetail.constraints.length})</span>
                  </div>
                  <div className="text-slate-700 truncate">
                    {protocolDetail.constraints.join(" • ")}
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="p-4 text-center text-[11px] text-slate-400 italic">
              No active protocol selected.
            </div>
          )}
        </div>
      </div>

      {/* Builder Modal */}
      {showBuilder && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center z-50 p-4">
          <div className="bg-white border border-slate-300 w-full max-w-2xl max-h-[90vh] overflow-y-auto p-6 space-y-4 font-mono text-xs rounded-2xl shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-300 pb-3">
              <h3 className="font-bold text-sm text-slate-900 uppercase tracking-wider flex items-center space-x-2">
                <FlaskConical className="w-4 h-4 text-indigo-700" />
                <span>Protocol Specification Builder</span>
              </h3>
              <button onClick={() => setShowBuilder(false)} className="text-slate-400 hover:text-slate-900 p-1 rounded-lg hover:bg-slate-100">
                <X className="w-4 h-4" />
              </button>
            </div>

            {errorMsg && (
              <div className="bg-red-50 border border-red-300 text-red-800 text-xs p-3 rounded-xl">
                {errorMsg}
              </div>
            )}

            <form onSubmit={handleCreateProtocol} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-slate-800 uppercase tracking-wider mb-1">Protocol Identifier</label>
                <input
                  type="text"
                  value={protoName}
                  onChange={(e) => setProtoName(e.target.value)}
                  className="w-full text-xs border border-slate-300 px-3 py-2 bg-white rounded-lg focus:border-slate-900 focus:outline-hidden"
                  required
                />
              </div>

              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="block text-xs font-bold text-slate-800 uppercase tracking-wider">Parameters</label>
                  <button
                    type="button"
                    onClick={handleAddParameter}
                    className="text-xs text-indigo-800 hover:text-slate-900 font-bold flex items-center space-x-1 uppercase"
                  >
                    <Plus className="w-3 h-3" />
                    <span>Add Parameter</span>
                  </button>
                </div>

                <div className="space-y-2">
                  {parameters.map((p, idx) => (
                    <div key={idx} className="flex items-center space-x-2 bg-slate-50 p-2 border border-slate-300 rounded-xl">
                      <input
                        type="text"
                        placeholder="Name"
                        value={p.name}
                        onChange={(e) => handleParamChange(idx, "name", e.target.value)}
                        className="w-28 text-xs border border-slate-300 px-2 py-1 bg-white rounded-lg"
                        required
                      />
                      <select
                        value={p.type}
                        onChange={(e) => handleParamChange(idx, "type", e.target.value)}
                        className="text-xs border border-slate-300 px-2 py-1 bg-white rounded-lg"
                      >
                        <option value="continuous">continuous</option>
                        <option value="integer">integer</option>
                        <option value="categorical">categorical</option>
                      </select>

                      {p.type === "categorical" ? (
                        <input
                          type="text"
                          placeholder="A,B,C"
                          value={p.categories}
                          onChange={(e) => handleParamChange(idx, "categories", e.target.value)}
                          className="flex-1 text-xs border border-slate-300 px-2 py-1 bg-white rounded-lg"
                          required
                        />
                      ) : (
                        <div className="flex items-center space-x-1 flex-1">
                          <input
                            type="number"
                            step="any"
                            placeholder="Min"
                            value={p.minBound}
                            onChange={(e) => handleParamChange(idx, "minBound", e.target.value)}
                            className="w-16 text-xs border border-slate-300 px-2 py-1 bg-white rounded-lg"
                            required
                          />
                          <span>-</span>
                          <input
                            type="number"
                            step="any"
                            placeholder="Max"
                            value={p.maxBound}
                            onChange={(e) => handleParamChange(idx, "maxBound", e.target.value)}
                            className="w-16 text-xs border border-slate-300 px-2 py-1 bg-white rounded-lg"
                            required
                          />
                        </div>
                      )}

                      <input
                        type="text"
                        placeholder="Units"
                        value={p.units}
                        onChange={(e) => handleParamChange(idx, "units", e.target.value)}
                        className="w-16 text-xs border border-slate-300 px-2 py-1 bg-white rounded-lg"
                      />

                      {parameters.length > 1 && (
                        <button
                          type="button"
                          onClick={() => handleRemoveParameter(idx)}
                          className="text-slate-400 hover:text-red-700 p-1 rounded-md"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4 border-t border-slate-300 pt-3">
                <div>
                  <label className="block text-xs font-bold text-slate-800 uppercase tracking-wider mb-1">Objective Name</label>
                  <input
                    type="text"
                    value={objName}
                    onChange={(e) => setObjName(e.target.value)}
                    className="w-full text-xs border border-slate-300 px-3 py-2 bg-white rounded-lg"
                    required
                  />
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-800 uppercase tracking-wider mb-1">Direction</label>
                  <select
                    value={objDirection}
                    onChange={(e) => setObjDirection(e.target.value as any)}
                    className="w-full text-xs border border-slate-300 px-3 py-2 bg-white rounded-lg"
                  >
                    <option value="maximize">maximize</option>
                    <option value="minimize">minimize</option>
                  </select>
                </div>
              </div>

              <div className="pt-2 flex justify-end space-x-3 border-t border-slate-300">
                <button
                  type="button"
                  onClick={() => setShowBuilder(false)}
                  className="px-4 py-2 border border-slate-300 text-slate-700 hover:bg-slate-100 font-bold uppercase tracking-wider text-xs rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="px-5 py-2 bg-slate-900 text-white hover:bg-slate-800 font-bold uppercase tracking-wider text-xs border border-slate-900 rounded-xl disabled:opacity-50"
                >
                  {isSubmitting ? "Creating..." : "Save Spec"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </aside>
  );
}
