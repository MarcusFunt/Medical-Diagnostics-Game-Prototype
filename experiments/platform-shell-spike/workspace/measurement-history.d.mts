export interface CurrentMeasurement {
  evidenceId: string; sourceMs: number; recordedMs: number; label: string;
  value: number; reference: string; method: string;
}
export interface HistoricalMeasurement {
  daysBefore: number; value: number; reference: string; evidenceIds: string[];
}
export interface MeasurementGroup {
  key: string; name: string; unit: string; current: CurrentMeasurement[];
  historical: HistoricalMeasurement[]; distinctTimes: number; mixedMethods: boolean;
}
export function measurementHistory(evidence: unknown, elapsedMs: number): MeasurementGroup[];
export function scatterGeometry(points: CurrentMeasurement[]): null | {
  width: number; height: number; left: number; right: number; top: number; bottom: number;
  startMs: number; endMs: number; minimum: number; maximum: number;
  points: (CurrentMeasurement & {x: number; y: number})[];
};
