# Pathology composition

The `adult-pathology-v4` model adds three playable adult anaemia profiles
to the existing clinical workspace. Select an **Adult assessment · fatigue**
case or **Generate anaemia assessment** in the case library. Existing v1–v3
encounters keep their original models and stored results.

## Composition contract

`experiments/gate-a/pathology_composition.py` combines selected components at
a severity greater than zero and at most one. A component contributes
unit-checked changes to additive variables. Each derived variable has one
rule with declared inputs. Rules are evaluated in dependency order. Unknown
components, incompatible units, duplicate rule ownership, cycles and values
outside declared bounds are rejected. The result includes a contribution
trace for tests and future developer tooling.

`anaemia_pathology.py` defines the first component set. Absolute iron
deficiency reduces iron stores. Chronic inflammation reduces available iron
and marrow drive. The interaction between stores and inflammation feeds
available iron, which feeds marrow drive. The model projects this shared
state into haemoglobin, red-cell indices, ferritin, serum iron, transferrin,
transferrin saturation, soluble transferrin receptor, CRP and pulse.

## Playable profiles

| Profile | Illustrative pattern |
| --- | --- |
| Iron deficiency | Low haemoglobin, low ferritin and low transferrin saturation |
| Anaemia of inflammation | Low haemoglobin, raised CRP, low saturation and preserved or raised ferritin |
| Coexistence | Both components act on shared iron availability. Ferritin can fall within the displayed reference interval |

The investigation results, patient reports, examinations and grading use the
same versioned encounter. The player can order a blood count, iron studies,
CRP and soluble transferrin receptor. Results are captured and released through
Gate A, with their original snapshot and acquisition identity retained on
restore. Grading distinguishes the hidden reference diagnoses from support
provided by the player's cited findings. An isolated low haemoglobin does
not establish the cause.

## Extending the model

Declare variables with units and bounds, register component effects, and add
derived rules with explicit dependencies. Project the resulting values into
shared patient state and expose only investigations whose inputs are available.
Add single-component, combined, boundary, recovery and grading tests before
publishing a new model version. Keep older version implementations available
for existing encounters.

## Limitations

This is a fictional, bounded, chronic-equilibrium teaching model. Coefficients,
severity ranges, reference intervals and release times are illustrative.
The model has no acute treatment response, biological sampling noise, validated
patient-level predictions or modeled cause of chronic inflammation. Its
soluble transferrin receptor interval is an illustrative assay-specific
interval. The marker can be affected by other conditions. A raised CRP alone
does not establish anaemia of inflammation, and mixed cases can remain
uncertain in real practice.

The following sources informed the qualitative relationships. They do not
validate the numerical equations or the grading rules.

- [British Society of Gastroenterology guideline on iron deficiency anaemia](https://gut.bmj.com/content/70/11/2030)
- [Weiss, Ganz and Goodnough, Anemia of inflammation](https://pmc.ncbi.nlm.nih.gov/articles/PMC6536698/)

## Verification

Run from the repository root

~~~powershell
python -m unittest discover -s experiments/gate-a -p test_pathology_composition.py -v
python -m unittest discover -s experiments/gate-a -p "test_*.py"
~~~

## Overnight rubric refinement

New v4 submissions record adult-anaemia-composition-rubric/2. The debrief
recomputes evidence roles from released observations rather than accepting
stored role labels, and missing evidence is relative to the selected claims.
The teaching workup includes cause-relevant tests, not only the CBC. Completing
the workup does not automatically support a claim: the learner must cite
relevant observations. Unmarked historical submissions retain /1 semantics
and their existing debrief. None of the rules is a clinical recommendation.
