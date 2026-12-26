# The whole-body physiological model

Status: bounded fictional teaching model, not clinically validated. The
coefficients are engineering assumptions chosen so that a simulated encounter
is internally consistent and moves in the direction a clinician would expect.
They are not clinical prediction equations, reference intervals, diagnostic
criteria, severity scores or treatment guidance. No clinical use is claimed or
supported.

## Why

The authored fictional cases were built one condition family at a time. Each
family carried its own small model with its own list of variables, so a case
could only answer the investigations its family defined. Everything else came
back `not_modeled`, which the availability audit measured: 70 of 82 encounters
could be identified purely by which orders were unsupported, without reading a
single result. The newer families also answered "I'm not sure" to 10 to 14 of
the 17 standard interview topics, because the answers were authored text and
nobody had authored those.

Both are the same problem. There was no patient underneath the case, only the
findings someone had written down for it.

## What replaces it

One graph, which every patient runs through.

| Part | Module | Owns |
| --- | --- | --- |
| Input contract | `experiments/gate-a/body_spec.py` | Constitution, historical exposures, mechanisms and duration |
| Physiology | `experiments/gate-a/body_model.py` | Mechanisms, loads, drives and every derived quantity |
| Fitting | `experiments/gate-a/body_fitting.py` | Solving a partial case kernel back onto mechanisms |
| Projection | `experiments/gate-a/body_observations.py` | Panels, vitals, examinations and what the patient reports |

The graph is built on the existing `pathology_composition` engine, which
already checks units, rejects two owners for one variable, orders rules by
dependency and fails closed on a cycle or an out-of-range value.

### Mechanisms, loads and drives

A **mechanism** is a pathophysiological process a case can switch on with a
severity in (0, 1]: `pneumonic_consolidation`, `acute_tubular_injury`,
`cholestasis`, `primary_adrenal_insufficiency`. There are 39.

Mechanisms add to **loads**. Several mechanisms may load the same process,
which is how a smoker having an asthma attack ends up more obstructed than
either alone, and how pneumonia loads gas exchange, infection and inflammation
together rather than requiring a case author to remember all three.

A **drive** is a load capped at 1, and drives are what the physiology reads.
Capping is what lets an extreme combination saturate instead of leaving the
modelled range.

Everything else, about 150 quantities, is derived by exactly one rule in
dependency order.

### The couplings are the point

A family-shaped model cannot express a disease whose effects cross organs. In
one graph they fall out without being written twice:

- Failing kidneys make less erythropoietin, so chronic kidney disease comes
  with an anaemia that no anaemia model had to be told about.
- A falling cardiac output lowers renal perfusion, so a failing heart raises
  the creatinine.
- Haemoglobin is a concentration, so dehydration raises it and antidiuresis
  lowers it.
- Diseased lungs cannot compensate for a metabolic acidosis, because the
  compensation term is scaled by ventilatory capacity.
- Chloride is derived from sodium, bicarbonate and the unmeasured anions
  actually present, so the anion gap can never contradict the acids.
- The fall in bicarbonate and the rise in the anion gap are driven by the same
  coefficient, so a delta-delta reading means something.

### Time

Mechanisms act for a stated duration, and the measurements follow their own
timescales. A hypoproliferative anaemia takes weeks, haemolysis days, a bleed
shows in the haemoglobin only once plasma has refilled, and retained solute
accumulates over hours. A patient with pneumonia on day one does not have the
anaemia of chronic disease.

A patient carries processes of different ages at once, so there is no single
clock. Three run in parallel — `marrow_hours`, `haemolysis_hours` and
`acute_hours` — and a mechanism ages on the clocks of the processes it drives.
A kidney that has been failing for a year beside an infection two days old
keeps both ages: adding the infection does not reset the kidney's anaemia. Each
clock takes the age of the longest-standing mechanism acting on it, which is
what the state of that process reflects; a mechanism's own age comes from
`DiseaseLoad.durations`, and anything that mapping omits falls back to the
case's `elapsed_hours`.

### A state, not a list of numbers

Every derived quantity is clamped into a plausible range, and clamping two of
them separately can break a relationship that holds by definition. Haemoglobin,
haematocrit and cell haemoglobin concentration are one identity; so are
haemoglobin, cell count and haemoglobin per cell; so are sodium, chloride,
bicarbonate and the anion gap; so are pH, bicarbonate and carbon dioxide.
Dependent quantities are therefore clamped only at the edge of what any human
state could reach, and the identities are checked, not assumed: every
mechanism alone and all 741 pairs of mechanisms at full severity are tested
against all four.

### Conservation

A bleed removes cells and plasma in the same proportion, so at the moment it
happens the haemoglobin is unchanged while the patient is tachycardic and
hypotensive. Plasma then refills over about two days and the cell deficit
remains, which is when the haemoglobin falls. Red cell mass and plasma volume
are separate quantities for that reason, and the shed volume is counted once:
a bleed cannot make blood.

### Two methods, one quantity

Pulse oximetry and an arterial sample measure the same oxygen saturation by
different methods, and the probe reads a little high. Both are modelled, which
is why a well patient's recorded saturation is 99 and their arterial sample is
96. This follows the ownership rule in the shared patient specification: a
quantity is distinct from a measurement of that quantity.

## The boundary with the case generator

The generator picks a diagnosis, turns it into mechanisms, settles the body,
and only then has the AI write the life story. The body publishes the slots
the generator must fill and refuses a history that contradicts them: a male
patient with a menstrual history, a quit date without a smoking history, a
menstrual history at 71.

Exposures are the hinge. `pack_years`, `alcohol_units_per_week`,
`established_kidney_disease` and the rest are converted into mechanism load by
`exposure_mechanisms`, in one place, so the written history and the measured
numbers cannot drift apart. The AI cannot describe a lifelong smoker whose
lungs do not know it.

## Fitting a partial kernel

A kernel from a published case report states measured values, not severities,
and states only some of them. `body_fitting.fit` searches for the severities
and set-points that reproduce what is stated:

1. Where no candidate mechanism can move a value materially, and one of the
   patient's own set-points explains it completely, it is a person and not a
   disease. A haemoglobin of 118 in a well patient is just their haemoglobin.
2. Otherwise coordinate descent over mechanism severity, on a fixed grid
   refined a fixed number of times, with a small penalty on total severity so
   the simplest sufficient explanation wins.
3. Remaining error is absorbed into set-points, inside their healthy range.

Error is measured in tolerances, not per cent: 0.03 for arterial pH, 1.5 mmol/L
for sodium, 2 points for pulse oximetry, 6% elsewhere. The search is
deterministic, so one kernel always yields one patient.

Set-points the source does not state can be searched alongside severity, with
bounds where the source constrains one without stating it. `elapsed_hours` is
the one to be careful with: it is how long the mechanisms have been acting at
their current severity, not how long the patient has been unwell, and leaving
it unbounded lets the fit explain any awkward value by making the illness
recent. Bound it wherever the history says anything at all.

What it cannot match it names. A kernel the body cannot reproduce is a fact
about the model's coverage and is returned rather than approximated.

### Worked example

A published case of iron deficiency anaemia with pica (J Med Case Reports 2017,
CC BY) states 15 values and no iron studies, gives a body mass index instead of
height and weight, and leaves every severity blank. The fit matches all 15,
and derives what the report never gave: ferritin 15 µg/L, transferrin
saturation 12%, red cell distribution width 15.4%. The textbook picture
appears without anyone authoring it.

## What this changes for the game

- Every panel can be ordered for every patient, so an irrelevant test reads
  normal instead of absent. That is a result the player has to interpret, and
  it removes the free clue the order menu was giving away.
- Every interview topic resolves against the body, so no patient has to be
  told in advance which questions they can answer. The model says whether the
  experience is there and how strong; the game turns it into the patient's own
  words.
- Examination findings are graded from the same state as the laboratory
  values, so the two cannot disagree.

The game now does this. `adult-whole-body-v18` is a playable case family that
generates its patient from this model; see
[WHOLE-BODY-CASE-FAMILY.md](WHOLE-BODY-CASE-FAMILY.md).

## Acceptance checks

`experiments/gate-a/test_body_model.py`, 56 tests:

- **Structure.** Every derived quantity has exactly one rule; evaluation does
  not depend on selection order; unknown mechanisms, unknown set-points and
  out-of-range severities fail closed; every mechanism alone and all of them
  together stay finite and inside the modelled range at 0, 24 and 8760 hours.
- **A well patient.** Sits exactly at their own set-points, reads inside the
  reference interval on every panel, volunteers nothing, denies every symptom
  and has a negative dipstick.
- **Coverage.** Sixteen scenarios across every organ system, each resolving
  every panel for both sexes, every examination region and every interview
  topic, with an irrelevant panel reading normal.
- **Direction.** Thirty checks that each mechanism moves the right
  measurements the right way, including the separations a clinician actually
  uses: iron deficiency against the anaemia of inflammation on ferritin and
  saturation, volume depletion against tubular injury on urine sodium,
  cholestasis against hepatitis on the enzyme pattern, raised gap against
  normal gap acidosis, and primary against central adrenal failure on
  corticotropin.
- **Fitting.** Determinism, parsimony, derivation of the unstated rest of the
  patient, and honest reporting of an unreachable kernel.

### Stores are not supply

Ferritin reports the iron stores. The marrow lives on what actually reaches
it, which once the stores are empty is whatever the gut absorbs against the
ongoing loss. The two are modelled separately, through an individual
`iron_absorption_reserve`, because the alternative cannot represent an
everyday patient: an empty ferritin sits beside a haemoglobin of 109 for years
in one person and beside 40 in another, and tying the haemoglobin to the store
level alone forces those to be the same patient.

The general shape of that mistake is worth remembering while extending this
model. Where two measurements of one system appear to contradict each other,
the usual cause is that one variable is standing for two different facts.

### Reachable severity

Iron availability acts on the marrow through a steep curve rather than a
linear term: stores empty first with the haemoglobin nearly held, and only
then does it fall away. This is the order the measurements change in, and it
is what makes a published haemoglobin of 18 g/L reachable; a linear term
stopped at about 80.

Note what "severity 1.0" means for a depletion mechanism. Stores cannot be
emptier than empty, so a ferritin of 3 µg/L pins the mechanism at its ceiling
whatever else is true, and the severity of the resulting anaemia then comes
from duration rather than from a higher number. A fitted severity of 1.0 is
therefore not by itself evidence that the model has run out of range.

### Unknown is not normal

A complete set of numbers is not a complete patient. For a patient the
generator invented, every value is the model's own by construction. For a case
replayed from a real report, only some values are documented, and the model's
value for the rest is a guess about a person nobody measured. Every
observation, vital sign and interview answer therefore carries a `source` of
`reported` or `simulated`; `panel`, `vitals` and `symptom_report` take the set
of codes a source actually states, and mark everything else simulated. An
undocumented topic is unknown, not a denial, so the game can replay the
evidence and withhold the guesses instead of putting a confident "no" in a real
patient's mouth. This keeps evidence replay separate from simulated results,
and leaves the richer authored cases free to answer in their own words.

### One finding, two causes

A megaloblastic marrow is a finding, not a diagnosis. Cobalamin deficiency and
folate deficiency both enlarge the cells and both raise homocysteine, so they
are separated the way they are separated in practice: methylmalonic acid rises
only in the cobalamin arm, and only the cobalamin arm damages the posterior
columns, which shows as reduced vibration sense, an unsteady gait and
paraesthesia. The `haematinics` panel reports all four markers. The generic
`megaloblastic_deficiency` mechanism has been replaced by `cobalamin_deficiency`
and `folate_deficiency` for that reason: a case that left the cause unstated
produced a patient whose own measurements contradicted their marrow.

### Effort, not only gas exchange

Breathing rate and pulse answer to the work of breathing as well as to the
blood gases. An earlier version derived both from gas exchange alone, so a
severe asthma attack came out with a rate of 16 and a pulse of 75 beside a
saturation of 86%, while the examination said the breathing was laboured.
Airflow obstruction now drives the chemoreceptors directly, since the drive
cannot be derived from the resulting saturation without a cycle, and it adds
to both the rate and the pulse: a maximal attack gives a rate of 26, a pulse of
98 and a saturation of 89. The same fault had a mirror image, found while
checking the fix: a depressed respiratory centre kept a normal rate while its
carbon dioxide climbed to 63 mmHg. Hypoventilation now slows the rate, as it
does in the patient.

### Dryness and concentration are two facts

The circulation feels the whole extracellular deficit. A blood count measures
the plasma that is left, and the interstitium keeps refilling it. One variable
stood for both, so maximum salt and water loss gave a haemoglobin of 210 g/L, a
haematocrit of 62% and an albumin of 60 g/L, where real dehydration concentrates
the blood by 10 to 20%. `circulating_volume_ratio` now carries the deficit the
heart and kidneys answer to, `plasma_volume_ratio` carries the concentration,
and the concentration effect saturates. The same patient reads haemoglobin 156,
haematocrit 46 and albumin 47 while the pulse, blood pressure, capillary refill,
urine and urea are exactly as severe as before. A bleed is still plasma removed
directly, so its term is buffered on neither side.

### Carbon dioxide marks the severity of an attack

An obstructed patient breathes harder and blows carbon dioxide off; it rises
only when the work of breathing outruns what the muscles can keep up. Adding
obstruction to the carbon dioxide at every severity made every asthmatic
hypercapnic, which in a real patient marks a life-threatening attack. The curve
now runs 37 mmHg at a mild attack, 36 at a moderate one, 35 at a severe one and
52 at a maximal one, and `respiratory_fatigue` lets the breathing rate fall back
as the patient tires, which is the danger sign at the bedside. The hypoxaemia of
asthma is scattered ventilation-perfusion ratios rather than true shunt, so it
narrows again once ventilation itself fails and simple hypoventilation takes
over.

### Each patient has their own normal values

Set-points were the model's own defaults for everyone, so an untouched
thyrotropin read exactly 1.8 mIU/L in 480 of 520 generated cases: a free clue
that the thyroid was not the answer. The generator now draws each set-point per
patient, inside the reference interval and by sex where sex changes it. That
breaks an assumption the grading rested on, because a man whose haemoglobin runs
174 g/L can lose 30 g/L to a chronic illness and still sit inside the
laboratory's range: true of the patient, and unprovable for the player. The
generator checks the patient it drew against the same gates the grader reads and
raises the defining mechanism only while the answer cannot be shown.

The check exposed mechanisms too weak to produce their own diagnosis from a
normal starting point: undernutrition could not take an albumin below 36 g/L
where real protein-energy undernutrition runs 20 to 30, folate deficiency
bottomed out at 6.5 nmol/L, and salt-losing hyponatraemia reached only
133 mmol/L because the patient lost salt without replacing it with water.
Volume depletion now drives vasopressin, retained water deepens the fall, and a
dry kidney conserves sodium as hard as a dry kidney does, which is the finding
that separates hypovolaemic hyponatraemia from inappropriate antidiuresis.

### Found by playing, not by the tests

Twelve generated cases read end to end found two more. Renal anaemia began with
the first nephron lost and ran too deep, so a creatinine of 102 came with a
haemoglobin of 121; the surviving kidney keeps making erythropoietin until a
good deal of it has gone, and the curve now reads 138 at a creatinine of 102 and
92 at 301. A lobar pneumonia was mapped as a sixth of a systemic infection, so
the severest case ran a temperature of 38.1 with a white-cell count of 11.9, and
septic shock kept a systolic pressure of 111 beside a lactate of 4. A severe
pneumonia now reads 38.9 Cel, 16.8 and a pulse of 107, and sepsis drops the
pressure as it dilates.

## Calibration and validation

These are not the same thing and the difference matters here. The model was
adjusted while the first real kernel was in front of it, which makes that case
calibration, not evidence. Nothing in this document should be read as a claim
that the model has been validated against real patients.

What a real validation needs, and does not yet have:

- held-out cases, fitted once, by a run that cannot change the model;
- a source identifier, units, the time each sample was taken and who recorded
  it, carried with every value;
- an explicit mark on each finding saying whether it was measured or inferred,
  which `source` now provides;
- a count of failures by direction, so that several cases missing the same way
  is visible as a pattern rather than absorbed one at a time.

Until a held-out set exists, every kernel result in this document is a worked
example of the fitting machinery, not a measure of accuracy.

## Known limits found by real cases

**A published iron deficiency, haemoglobin 7% low.** Held to the chronic
duration its history implies, the model reproduces 19 of the 20 values that
case report states and lands the haemoglobin at 102 against a reported 109. In
the model a serum iron of 3.9 µmol/L forces a lower haemoglobin than this
patient actually had. The fit reaches 109 exactly only by making the deficit a
fortnight old, which contradicts the report, so the shortfall is left visible
and pinned as a test rather than fitted away.

## Limits

Diagnosis-only adult encounters, as before. No treatment, no paediatrics, no
pregnancy beyond a plasma volume effect, no disease ontology. The graph is
evaluated at one point in clinical time from a stated duration; it is not an
integrator, and a case that needs a changing trajectory within one encounter
is not covered. Pulse remains separate and can later own the cardiovascular
variables under the existing ownership rules, which is why those variables have
one owner and declared units.

Nothing here is wired into the game yet. The model, its contract, its fitting
and its observations are a library with its own tests; Gate A's investigation,
persistence and grading still run on the per-family case models. Green tests
here establish the library's behaviour, not end-to-end gameplay, and the
migration is a separate piece of work.

Above all: internal consistency is not clinical accuracy. These checks show
the model does not contradict itself and points the right way. They do not
show that any number it produces is correct, and clinical review remains a
separate gate.
