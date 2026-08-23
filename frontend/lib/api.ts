const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface ParameterSpec {
  name: string;
  displayName: string;
  type: "continuous" | "integer" | "categorical";
  bounds?: [number, number];
  categories?: string[];
  units?: string;
}

export interface DerivedFromSpec {
  expression: string;
  inputs: string[];
}

export interface ObjectiveSpec {
  name: string;
  displayName: string;
  direction: "maximize" | "minimize";
  derivedFrom?: DerivedFromSpec;
}

export interface ProtocolSummary {
  filename: string;
  id: string;
  name: string;
}

export interface ProtocolDetail {
  name: string;
  displayName: string;
  noiseModel: string;
  parameters: ParameterSpec[];
  objective: ObjectiveSpec;
  constraints?: string[];
  columns: string[];
  columnDisplayNames: string[];
  log: Record<string, any>[];
}

export interface CandidateResult {
  candidateIndex: number;
  recommendation: Record<string, any>;
  prediction: {
    mean: number;
    pi_lower: number;
    pi_upper: number;
  };
  acquisition: {
    value: number;
  };
  rationale: string;
}

export interface RecommendationResponse {
  status: "success" | "insufficient_data";
  message?: string;
  batchSize?: number;
  recommendation?: Record<string, any>;
  prediction?: {
    mean: number;
    pi_lower: number;
    pi_upper: number;
  };
  acquisition?: {
    value: number;
  };
  rationale?: string;
  y_best_so_far?: number;
  batch?: CandidateResult[];
}

export interface SurrogateResponse {
  status: "success" | "insufficient_data" | "unsupported";
  message?: string;
  p1?: { name: string; displayName: string; vals: number[] };
  p2?: { name: string; displayName: string; vals: number[] };
  objective?: { name: string; displayName: string };
  zMean?: number[][];
  zStd?: number[][];
  observations?: Record<string, number>[];
  slices1D?: {
    paramName: string;
    paramDisplayName: string;
    x: number[];
    mean: number[];
    piUpper: number[];
    piLower: number[];
    observations: { x: number; y: number }[];
  }[];
}

export interface EvaluationResponse {
  totalCompleted: number;
  bestObserved: number;
  objectiveName: string;
  direction: string;
  convergenceHistory: { step: number; bestObserved: number }[];
}

export interface DiagnosticsResponse {
  status: "success" | "insufficient_data";
  message?: string;
  nSamples?: number;
  metrics?: {
    mae: number;
    rmse: number;
    r2Score: number;
    picpCoverage: number;
  };
  observations?: {
    observationIndex: number;
    actual: number;
    predicted: number;
    stdDev: number;
    residual: number;
    inConfidenceInterval: boolean;
  }[];
}

export interface ParetoResponse {
  status: "success" | "insufficient_data";
  message?: string;
  totalCompleted?: number;
  paretoCount?: number;
  objectives?: { name: string; displayName: string; direction: string }[];
  paretoPoints?: Record<string, any>[];
}

export async function fetchProtocols(): Promise<ProtocolSummary[]> {
  const res = await fetch(`${API_BASE_URL}/api/protocols`, { cache: "no-store" });
  if (!res.ok) throw new Error("Failed to fetch protocols");
  return res.json();
}

export async function fetchProtocolDetail(configName: string): Promise<ProtocolDetail> {
  const res = await fetch(`${API_BASE_URL}/api/protocols/${configName}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch protocol detail for ${configName}`);
  return res.json();
}

export async function createProtocol(data: {
  name: string;
  parameters: any[];
  objective: any;
  constraints?: string[];
  noise_model: string;
}): Promise<{ status: string; filename: string; name: string }> {
  const res = await fetch(`${API_BASE_URL}/api/protocols`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Failed to create protocol");
  }
  return res.json();
}

export async function deleteProtocol(configName: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/protocols/${configName}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error("Failed to delete protocol");
}

export async function logExperiment(configName: string, rawData: Record<string, any>): Promise<{ experimentId: string; message: string }> {
  const res = await fetch(`${API_BASE_URL}/api/experiments`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ config_name: configName, raw_data: rawData }),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Failed to log experiment");
  }
  return res.json();
}

export async function fetchRecommendation(configName: string, batchSize: number = 1): Promise<RecommendationResponse> {
  const res = await fetch(`${API_BASE_URL}/api/recommendations`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ config_name: configName, batch_size: batchSize }),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Failed to calculate recommendation");
  }
  return res.json();
}

export async function fetchSurrogateModel(configName: string): Promise<SurrogateResponse> {
  const res = await fetch(`${API_BASE_URL}/api/surrogate/${configName}`, { cache: "no-store" });
  if (!res.ok) throw new Error("Failed to fetch surrogate model data");
  return res.json();
}

export async function fetchEvaluation(configName: string): Promise<EvaluationResponse> {
  const res = await fetch(`${API_BASE_URL}/api/evaluation/${configName}`, { cache: "no-store" });
  if (!res.ok) throw new Error("Failed to fetch evaluation data");
  return res.json();
}

export async function fetchDiagnostics(configName: string): Promise<DiagnosticsResponse> {
  const res = await fetch(`${API_BASE_URL}/api/diagnostics/${configName}`, { cache: "no-store" });
  if (!res.ok) throw new Error("Failed to fetch diagnostics data");
  return res.json();
}

export async function fetchParetoFrontier(configName: string): Promise<ParetoResponse> {
  const res = await fetch(`${API_BASE_URL}/api/pareto/${configName}`, { cache: "no-store" });
  if (!res.ok) throw new Error("Failed to fetch pareto frontier data");
  return res.json();
}
