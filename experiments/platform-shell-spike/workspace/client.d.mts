import type { DecodedWaveform } from "./waveform.mjs";
import type { DecodedVolume } from "./volume.mjs";
import type { DecodedCine } from "./cine.mjs";
export interface PlatformArtifact {
  artifact_id: string; modality: string; format: string;
  acquired_at_ms?: number; released_at_ms?: number; sha256?: string;
}
export interface PlatformOrder {
  order_id: string; investigation_id: string; status: string; ordered_at_ms: number;
  artifact_ids?: string[]; observation_ids?: string[];
}
export interface PlatformProjection {
  orders: PlatformOrder[]; artifacts: PlatformArtifact[];
  observations: { observation_id: string; code: { code: string }; value: number | null; unit: string }[];
}
export interface PlatformDefinition {
  investigation_id: string; version: string; label: string; method: string; result_schema: string;
  configuration_id?: string;
}
export interface LaboratoryOrder {
  order_id: string; panel_id: string; status: string; ordered_at_ms: number;
  released_at_ms?: number; source_time_ms?: number; source_revision?: number;
  sha256?: string; adapter_version?: string; engine_pin?: string;
  observations?: { code: string; unit: string; value: number | null; status: string }[];
}
export interface LaboratoryProjection { panel_id: string; panels?: { id: string; label: string }[]; available: boolean; orders: LaboratoryOrder[] }
export interface PulseTraceOrder {
  order_id: string; trace_id: string; status: string; ordered_at_ms: number;
  released_at_ms?: number; artifact?: PlatformArtifact;
}
export interface PulseTraceProjection {
  available: boolean; condition?: { id: string; label: string } | null;
  traces: { id: string; label: string }[]; orders: PulseTraceOrder[];
}
export interface PatientUtterance {
  question: string; answer: string; fact_refs: string[]; subjective_report: boolean; at_ms: number; evidence_id?:string;
}
export interface ClinicalVitals {
  temperature_c: number; respiratory_rate: number; spo2_percent: number; heart_rate: number; blood_pressure: string;
}
export interface ClinicalEvidence {
  id: string; kind: "interview" | "examination" | "investigation"; label: string;
  at_ms: number; source_ms: number; sha256: string;
  acquisition?: { acquisition_id: string; source_ms: number; source_revision: number; method: string };
  body: { question?: string; answer?: string; findings?: string[]; notes?: string[];
    measurements?: { name: string; value: number; unit: string; reference: string }[];
    qualitative?: { name: string; value: string; reference: string }[];
    artifact?: { artifact_id: string; modality: string }; vitals?: ClinicalVitals;
    collection_context?: { kind: "historical_chart"; days_before_encounter: number | null } };
}
export interface ClinicalProjection {
  presentation: { age: number; sex: string; chief_complaint: string; setting: string; initial_vitals: ClinicalVitals; model_version?: string; practice_version?: string };
  current_vitals: ClinicalVitals;
  exams: { id: string; label: string }[]; investigations: { id: string; label: string }[];
  diagnosis_catalog: { id: string; label: string }[];
  orders: { order_id: string; test_id: string; status: string; ordered_at_ms: number; release_at_ms: number; evidence_id?: string; cancelled_at_ms?: number; cancel_available?: boolean; captured_at_ms?:number; capture_kind?:"historical_chart"|"laboratory_sample"|"investigation_capture" }[];
  evidence: ClinicalEvidence[];
  unavailable_modalities?: { label: string; reason: string }[];
}
export interface ClinicalDebrief {
  reference_diagnoses: string[]; reference_explanation: string[]; rubric_version: string;
  dimensions: Record<string, { status: string; [key: string]: unknown }>;
  key_evidence: { item_id: string; observation: string; cited: boolean; supports: string[] }[];
  uncertainty: Record<string, string>; sources: { title: string; url: string }[];
}
export interface Projection {
  target_id: string;
  revision: number;
  elapsed_ms: number;
  status: string;
  data: {
    case_id?: string;
    clinical?: ClinicalProjection;
    debrief?: ClinicalDebrief;
    continuation_status?: string;
    orders?: Record<string, { status: string }>;
    released_results?: Record<string, Record<string, unknown>>;
    platform?: PlatformProjection;
    platform_configuration?: string;
    laboratory?: LaboratoryProjection;
    pulse_investigations?: PulseTraceProjection;
    dialogue_history?: PatientUtterance[];
    monitor?: unknown;
    [key: string]: unknown;
  };
}
export interface Session {
  playthrough_id: string;
  case_id: string;
  status: string;
  elapsed_ms: number;
}
export interface ReferenceSource {
  id: string; title: string; url: string; rights: string; availability: string; scope: string; citation: string;
}
export interface ProgressMetrics {
  completed:number;
  diagnostic_accuracy:Record<"correct"|"appropriate_uncertainty"|"partial"|"incorrect"|"not_assessed",number>;
  evidence_binding:Record<"supported"|"partial"|"insufficient"|"none_cited"|"not_assessed",number>;
  test_selection:Record<"core_released"|"incomplete"|"not_assessed",number>;
}
export interface ClinicalProgress {
  schema:"clinical-learning-progress/1";
  counts:{active_clinical:number;restore_blocked:number;engineering:number};
  overall:ProgressMetrics;
  by_family:(ProgressMetrics & {id:string})[];
  by_practice:(ProgressMetrics & {id:string})[];
}
export interface Snapshot {
  phase: "loading" | "ready" | "blocked" | "error";
  busy: boolean;
  databaseId: string;
  catalog: string[];
  clinicalCases?: { id: string; label: string; complaint: string }[];
  generationRoutes: { id: string; label: string; group: "practice" | "focused"; description: string }[];
  clinicalProgress: ClinicalProgress | null;
  platformCatalog: PlatformDefinition[];
  pulseConditions: { id: string; label: string }[];
  referenceSources: ReferenceSource[];
  sessions: Session[];
  projection: Projection | null;
  artifact: { item: string; data: Record<string, unknown>; text: string; waveform?: DecodedWaveform; volume?: DecodedVolume; cine?: DecodedCine } | null;
  auth: { connected: boolean; model: string | null; provider?: string };
  interviewQuestion: string;
  interviewIssue: string | null;
  interviewDraftError: boolean;
  pending: boolean;
  issue: string | null;
  message: string;
}
export interface ReviewBinding { databaseId: string; playthroughId: string; revision: number }
export class WorkspaceClient {
  constructor(options: { fetcher: typeof fetch; storage: Pick<Storage, "getItem" | "setItem" | "removeItem">; uuid: () => string });
  getSnapshot: () => Snapshot;
  subscribe: (listener: () => void) => () => void;
  initialize(requested?: string): Promise<void>;
  canAct(): boolean;
  csrfToken(): string;
  setInterviewQuestion(value: string): boolean;
  askPatient(useModel?: boolean): Promise<boolean>;
  beginSignIn(): Promise<string | false>;
  signOut(): Promise<boolean>;
  select(play: string): Promise<boolean>;
  start(caseId: string, providerConfiguration?: string, pulseCondition?: string): Promise<boolean>;
  refresh(): Promise<boolean>;
  command(kind: string, payload: Record<string, unknown>, reviewed?: ReviewBinding): Promise<boolean>;
  inspect(item: string): Promise<boolean>;
  monitorPreview(projection: Projection): Promise<DecodedWaveform>;
  inspectWaveform(artifactId: string): Promise<boolean>;
  inspectVolume(artifactId: string): Promise<boolean>;
  inspectCine(artifactId: string): Promise<boolean>;
  closeArtifact(): void;
  retry(): Promise<boolean>;
  discard(): void;
}
