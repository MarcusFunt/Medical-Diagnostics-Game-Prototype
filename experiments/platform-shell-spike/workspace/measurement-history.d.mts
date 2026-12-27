export interface CurrentMeasurement {
  evidenceId: string; sourceMs: number; recordedMs: number; label: string;
  value: number; reference: string; method: string; acquisitionId: string;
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

export interface MeasurementPair {baselineId: string; followupId: string;}
export function defaultMeasurementPair(group: MeasurementGroup): MeasurementPair;
export function measurementChange(group: MeasurementGroup, baselineId: string, followupId: string):
  | {status:"unavailable";reason:"select_two_samples"|"same_sample"|"identity_or_method_unknown"|"same_acquisition"|"different_method_or_panel"|"followup_not_later"}
  | {status:"comparable"; baseline:CurrentMeasurement;followup:CurrentMeasurement;unit:string;absoluteDelta:number;percentDelta:number|null;elapsedMs:number};
