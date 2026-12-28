# Cerebrospinal fluid assessment

The **Generate cerebrospinal fluid assessment** route creates a versioned adult
case, `adult-csf-assessment-v1`. Its findings are projected from a fictional
CSF compartment and the shared whole-body model. Existing case versions keep
their original menus. The route works through the existing investigation,
evidence and save/recovery workflow.

## Available investigations

| Group | Contents |
| --- | --- |
| Cell count and differential | White cells, absolute neutrophils, lymphocytes and mononuclear remainder, first and final tube red cells |
| Chemistry with paired glucose | Protein, CSF and serum glucose, calculated ratio, lactate |
| CSF and serum immunoglobulin studies | Paired albumin and IgG, albumin quotient, IgG index, paired kappa free light chains and index, oligoclonal band pattern |
| Pressure and pigments | Opening pressure and xanthochromia |
| Molecular panel | HSV-1/2, VZV, enterovirus, parechovirus, CMV, pneumococcus, meningococcus, H. influenzae, Listeria, group B streptococcus, E. coli K1 |
| Infection-associated markers | Cryptococcal antigen, VDRL, paired Lyme antibody index |
| Bacteriology | Gram stain and culture result |
| Neural antibodies | CSF NMDA receptor, LGI1, CASPR2, GABA-B receptor and AMPA receptor IgG |
| Serum neural antibodies | Separate serum results for the above, AQP4 and MOG |
| Cytology and flow | Cytology and flow pattern |

Individual numeric and qualitative tests can also be ordered. The same
underlying state is used for individual and grouped results. Orders retain the
sample-time result when released or restored. Bacteriology has a longer
fictional reporting delay.

## Model and interpretation

The 22 authored patterns include bacterial, viral, fungal and other
infection-associated presentations, intrathecal and systemic bands, neural
antibody patterns, nerve-root dysfunction, malignant involvement, blood,
sample contamination, raised pressure and nonspecific findings. Six seed
variants vary severity and timing and include some negative assays. These
are teaching patterns and do not establish an individual diagnosis.

Cell counts sum to the differential. Glucose is tied to serum glucose,
protein includes albumin and IgG contributions, and paired indices are
calculated from the corresponding concentrations. The barrier, cellular,
pressure and intrathecal drivers evolve independently. The grading system
requires compatible released evidence and examination where applicable.
An unresolved result remains possible.

## Limits

All numbers, timing constants, assay outcomes and reference intervals are
illustrative. No clinical calibration, sensitivity, specificity or
prevalence has been established. Age effects, treatments, blood contamination
correction, assay interference, detailed microbiology, imaging and sampling
technique are not modeled. Falling red cells across tubes do not reliably
exclude hemorrhage. Negative tests do not exclude infection or autoimmune
disease. Band patterns and indices are not specific to a single disease.
Serum and CSF are distinct specimens. This is not a clinical decision tool.

## References for test selection

- [ARUP autoimmune encephalitis](https://arupconsult.com/content/autoimmune-encephalitis)
- [ARUP multiple sclerosis](https://arupconsult.com/content/multiple-sclerosis)
- [ARUP CSF kappa free light chains and oligoclonal bands](https://arupconsult.com/ati/csf-kappa-free-light-chains-reflex-oligoclonal-banding)
- [Mayo Clinic Laboratories CSF glucose](https://www.mayocliniclabs.com/test-catalog/Overview/152)
- [Mayo Clinic Laboratories CSF lactate](https://www.mayocliniclabs.com/test-catalog/overview/601821)
