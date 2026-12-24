# Synthetic rubric reproduction queue

Developer-only fictional reproduction coordinates; not a new clinical study. The optional report matches the previous aggregate exactly when the reproduction rows are removed.

- 47 versioned cases had at least one unsupported authored reference after standardized history.
- 13 versioned cases had no modeled supported conclusion; these correspond to 7 distinct family/seed combinations before considering measurement protocol differences.
- These are review candidates, not proven defects. Preserve uncertainty when findings do not establish the latent reference.

## No supported modeled conclusion

| Protocol | Family | Seed | Missing reference labels | Deferral status |
|---|---|---:|---|---|
| adult-cardiac-v11 | adult-cardiac-v11 | 4 | filling_pressure_impairment | not offered |
| adult-cardiorenal-v13 | adult-cardiorenal-v13 | 1 | cardiac_associated_renal_impairment, heart_failure | not offered |
| adult-metabolic-v6 | adult-metabolic-v6 | 0 | volume_depletion | not offered |
| adult-metabolic-v6 | adult-metabolic-v6 | 6 | volume_depletion | not offered |
| adult-renal-v10 | adult-renal-v10 | 0 | volume_depletion | not offered |
| adult-respiratory-v8 | adult-respiratory-v8 | 4 | asthma | not offered |
| mixed-practice/1 | adult-metabolic-v6 | 0 | volume_depletion | not offered |
| mixed-practice/1 | adult-respiratory-v8 | 4 | asthma | not offered |
| mixed-practice/2 | adult-metabolic-v6 | 0 | volume_depletion | not offered |
| mixed-practice/2 | adult-respiratory-v8 | 4 | asthma | not offered |
| mixed-practice/3 | adult-renal-v10 | 0 | volume_depletion | not offered |
| mixed-practice/5 | adult-respiratory-v8 | 22 | asthma | not offered |
| mixed-practice/6 | adult-respiratory-v8 | 22 | asthma | appropriate_uncertainty |

## Missing-reference frequency across all 47 rows

| Label | Versioned rows |
|---|---:|
| volume_depletion | 16 |
| anemia_of_inflammation | 8 |
| asthma | 6 |
| cardiac_associated_renal_impairment | 4 |
| heart_failure | 4 |
| acute_tubular_injury | 3 |
| biliary_excretion_impairment | 3 |
| iron_deficiency_anemia | 3 |
| filling_pressure_impairment | 2 |
| extrarenal_solute_loss | 2 |

Prioritize reviewing volume-depletion evidence pathways (largest count), then inflammatory anaemia and respiratory ambiguity. Compare focused and measured variants at the same seed. These are engineering queue frequencies, not clinical prevalence; repeat versions may share latent profiles.

Full optional JSON: `.local/overnight-final-audits/rubric-reproduction-all.json`. Each row has version, seed, missing and supported labels, binding, available uncertainty/partial status and any invariant issue. It contains no patient records, measurements, raw dialogue or live identifiers.
