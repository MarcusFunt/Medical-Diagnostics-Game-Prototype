export interface Draft { leading: string; alternative: string; concurrent?: string; concurrent2?: string; reasoning: string; cited: string[] }
export interface DraftConflict { id: string; key: string; baseRevision: number; writer: string; draft: Draft }
export interface DraftSnapshot {
  status: "loading" | "ready" | "saving" | "conflict" | "error" | "submitted";
  draft: Draft; revision: number; conflicts: DraftConflict[]; submitted: boolean; error: string;
}
export function draftKey(databaseId: string, playthroughId: string): string;
export function emptyDraft(): Draft;
export function sameSubmittedDraft(a: Draft, b: Draft): boolean;
export class IndexedDraftStore {}
export class DraftSession {
  constructor(options: { store: IndexedDraftStore; key: string;
    journal: Pick<Storage, "getItem" | "setItem" | "removeItem">; writer: string; uuid: () => string });
  getSnapshot: () => DraftSnapshot;
  hasUnsavedChanges: () => boolean;
  subscribe: (listener: () => void) => () => void;
  open(): Promise<void>;
  edit(draft: Draft): boolean;
  flush(): Promise<boolean>;
  retry(): Promise<boolean>;
  resolve(id: string, keep: boolean): Promise<boolean>;
  seal(submitted?: Draft): Promise<void>;
  reset(): Promise<void>;
  dispose(): void;
}
