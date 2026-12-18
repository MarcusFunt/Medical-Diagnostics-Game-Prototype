import type { ContractMap } from "./platform-v1.types.js";

export function validate(kind: string, value: unknown): string[];
export function requireValid<K extends keyof ContractMap>(kind: K, value: unknown): ContractMap[K];
export function canonicalText(value: unknown): string;
