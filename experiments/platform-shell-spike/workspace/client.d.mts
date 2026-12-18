export interface Projection {
  target_id: string;
  revision: number;
  elapsed_ms: number;
  status: string;
  data: {
    case_id?: string;
    continuation_status?: string;
    orders?: Record<string, { status: string }>;
    released_results?: Record<string, Record<string, unknown>>;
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
export interface Snapshot {
  phase: "loading" | "ready" | "blocked" | "error";
  busy: boolean;
  databaseId: string;
  catalog: string[];
  sessions: Session[];
  projection: Projection | null;
  artifact: { item: string; data: Record<string, unknown>; text: string } | null;
  pending: boolean;
  issue: string | null;
  message: string;
}
export class WorkspaceClient {
  constructor(options: { fetcher: typeof fetch; storage: Pick<Storage, "getItem" | "setItem" | "removeItem">; uuid: () => string });
  getSnapshot: () => Snapshot;
  subscribe: (listener: () => void) => () => void;
  initialize(requested?: string): Promise<void>;
  canAct(): boolean;
  select(play: string): Promise<boolean>;
  start(caseId: string): Promise<boolean>;
  command(kind: string, payload: Record<string, unknown>): Promise<boolean>;
  inspect(item: string): Promise<boolean>;
  closeArtifact(): void;
  retry(): Promise<boolean>;
  discard(): void;
}
