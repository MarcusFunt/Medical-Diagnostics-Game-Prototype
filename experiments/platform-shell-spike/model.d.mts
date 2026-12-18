export type Mode = "clinical" | "sandbox";
export type Section = "overview" | "results";
export interface State {
  mode: Mode; section: Section; profileId: string; revision: number; timeMs: number;
  values: Record<string, number>; running: boolean; monitor: boolean; notice: string;
}
export interface Action {
  type: string; value?: string | number; code?: string;
}
export interface Row {
  code: string; label: string; unit: string; value: number; min: number; max: number; mutable: boolean;
}
export interface Identity { id: string; age: number; sex: string; version: string }
export const profiles: { id: string; label: string }[];
export function initialState(mode?: Mode): State;
export function reduce(state: State, action: Action): State;
export function derive(state: State): { rows: Row[]; projection: unknown | null; identity: Identity; profileLabel: string; clock: string };
