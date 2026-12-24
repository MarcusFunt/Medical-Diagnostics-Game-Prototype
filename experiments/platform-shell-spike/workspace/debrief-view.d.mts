import type { ClinicalEvidence, Projection } from "./client.mjs";
export interface DebriefView {
  summary: { key: string; label: string; status: string; display: string }[];
  rows: { id: string; label: string; cited: boolean; evidence: ClinicalEvidence | null }[];
  missingTests: { id: string; label: string }[];
  submitted: { leading: string; concurrent: string[]; differential: string[]; reasoning: string } | null;
  citedFindings: string[];
  missingFindings: string[];
  interpretation: string;
  missingDiagnoses: string[];
  next: string[];
}
export function debriefView(projection: Projection | null): DebriefView | null;
