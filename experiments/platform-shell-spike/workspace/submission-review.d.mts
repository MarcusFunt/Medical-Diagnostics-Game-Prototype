import type { Projection, ReviewBinding } from "./client.mjs";
import type { Draft } from "./drafts.mjs";
export interface SubmissionReview {
  binding: ReviewBinding;
  elapsedMs: number;
  draft: Draft;
  evidence: { id: string; label: string; acquiredAt: number | null; releasedAt: number | null; checksum: string | null; historicalDaysBefore?: number | null }[];
  automaticEvidence: { id: string; releasedAt: unknown }[];
  laboratoryEvidence: { id: string; sourceAt: number; releasedAt: number; checksum: string }[];
  outstanding: { id: string; label: string; status: string }[];
  payload: Record<string, unknown>;
}
export function makeReview(databaseId: string, projection: Projection, draft: Draft): SubmissionReview;
export function reviewIsCurrent(review: SubmissionReview | null, databaseId: string, projection: Projection | null, draft: Draft): boolean;
type ReviewStorage = Pick<Storage, "getItem" | "setItem" | "removeItem">;
export function rememberReview(storage: ReviewStorage, review: SubmissionReview): void;
export function forgetReview(storage: ReviewStorage): void;
export function recoverReview(storage: ReviewStorage, databaseId: string, projection: Projection | null, draft: Draft): { review: SubmissionReview | null; stale: boolean };
