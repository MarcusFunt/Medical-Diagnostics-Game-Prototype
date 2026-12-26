# Whole-body cross-system validation

The existing `adult-whole-body-v19` model contains five fictional scenarios.
The checks below exercise the pinned model through Gate A. They establish
internal consistency for these scenarios and do not establish clinical accuracy.

| Scenario | Mechanism checked | Relevant observations |
| --- | --- | --- |
| Iron deficiency with inflammation | Iron depletion and inflammatory restriction coexist | Haemoglobin, iron studies, ferritin, CRP |
| Chronic kidney impairment with anaemia | Reduced renal erythropoietin support | Haemoglobin, creatinine and renal history |
| Cardiac dysfunction with renal hypoperfusion | Reduced cardiac function affects renal perfusion | Ejection fraction, BNP and creatinine |
| Metabolic acidosis with impaired respiratory compensation | Acid accumulation and limited ventilation | Bicarbonate, arterial pH and PaCO2 |
| Cobalamin abnormalities with renal confounding | Cobalamin deficit and reduced marker clearance | B12, methylmalonic acid, homocysteine and creatinine |

`test_whole_body_cross_system.py` compares the shared state with interview
reports, examination findings, vital signs and all available panels for each
scenario at 0, 5 minutes and 2 hours. The existing
`test_whole_body_contract_v2.py` checks mechanism directions, version
boundaries and immutable collected samples. `test_whole_body_gate_a_v2.py`
exercises ordering, release, evidence submission, grading and restoration,
including rejection of rehashed fabricated observations.

~~~powershell
python -m unittest discover -s experiments/gate-a -p "test_whole_body_cross_system.py" -v
python -m unittest discover -s experiments/gate-a -p "test_whole_body_contract_v2.py" -v
python -m unittest discover -s experiments/gate-a -p "test_whole_body_gate_a_v2.py" -v
~~~

The literature library remains separate from the fictional patient state.
The tests do not use published case reports to calibrate the graph. The older
case versions and stored encounters are preserved.
