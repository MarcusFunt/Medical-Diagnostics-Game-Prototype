export interface DeveloperRule { code: string; unit: string; min: number; max: number; mutable: boolean }
export interface DeveloperParameter { unit: string; value: number }
export interface DeveloperCheckpoint {
  id: string; label: string; revision?: number; time_ms?: number;
  parameters?: Record<string, DeveloperParameter>; status: string;
}
export interface DeveloperState {
  status: string; database_id: string; revision: number; configuration_id: string | null;
  time_ms: number | null; parameters: Record<string, DeveloperParameter>; rules: DeveloperRule[];
  configurations: string[]; max_time_ms: number; checkpoints: DeveloperCheckpoint[];
  log: { command_id: string; kind: string; revision: number }[];
}
export interface DeveloperSnapshot {
  phase: string; enabled: boolean; authorized: boolean; busy: boolean;
  state: DeveloperState | null; pending: boolean; unreadable: boolean; message: string;
}
export class DeveloperClient {
  constructor(options: { fetcher: typeof fetch; csrf: () => string;
    storage: Pick<Storage, "getItem" | "setItem" | "removeItem">; uuid: () => string });
  getSnapshot: () => DeveloperSnapshot;
  subscribe: (listener: () => void) => () => void;
  initialize(): Promise<boolean>;
  login(token: string): Promise<boolean>;
  logout(): Promise<boolean>;
  refresh(): Promise<boolean>;
  command(kind: string, payload: Record<string, unknown>): Promise<boolean>;
  retry(): Promise<boolean>;
  discard(): void;
}
