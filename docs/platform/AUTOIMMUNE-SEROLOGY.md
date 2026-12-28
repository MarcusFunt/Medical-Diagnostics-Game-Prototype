# Autoimmune serology assessment

The focused **Generate autoimmune serology assessment** route adds a
versioned `adult-autoimmune-serology-v1` case family. Earlier case versions
retain their original investigation menus and saved results. The new family
projects organ context from the existing whole-body model and models additional
fictional immune endotypes. It does not replace Pulse or the existing game.

## Orderable tests

Each analyte can be ordered individually or in a related panel. Both use the
same underlying result for the same specimen. The catalog is defined in
`autoimmune_catalog.py`.

| Area | Included tests |
| --- | --- |
| Connective tissue | ANA by HEp-2 IFA and reciprocal titre, dsDNA, Smith, U1-RNP, Ro52, Ro60, La |
| Arthritis and sclerosis | CCP, rheumatoid factor, centromere, Scl-70, RNA polymerase III, PM/Scl |
| Myositis | Jo-1, PL-7, PL-12, EJ, OJ, Mi-2, MDA5, TIF1-gamma, NXP2, SAE, SRP, HMGCR |
| Vasculitis and renal | PR3, MPO, GBM, PLA2R, THSD7A |
| Antiphospholipid | Anticardiolipin and beta-2-glycoprotein I IgG/IgM, plus a separate functional lupus anticoagulant screen |
| Endocrine | TPO, thyroglobulin, TSH receptor, GAD65, IA-2, ZnT8, insulin antibody, 21-hydroxylase |
| Gut, gastric and liver | tTG IgA/IgG, EMA IgA, DGP IgA/IgG, total IgA, intrinsic factor, parietal cell, AMA/AMA-M2, SMA, F-actin, LKM-1, LC-1, SLA/LP, gp210, sp100 |
| Neurology | AChR binding, MuSK, LRP4, NMDA receptor, LGI1, CASPR2, GABA-B receptor, AMPA receptor, AQP4, MOG, Hu, Yo, Ri; selected separate CSF assays |
| Blistering skin disease | Desmoglein 1/3, BP180, BP230 |

There are also shared organ-context measurements and a focused examination.
The case set includes different antibody profiles for the same clinical
pattern, seronegative presentations and an incidental ANA-positive control.
A positive assay does not itself earn full evidence credit. The examination
and compatible released assay must both be cited.

## Limits

All results are fictional qualitative estimates. Except for the illustrative
ANA reciprocal titre and total IgA, assay-specific concentrations, calibration,
cutoffs and methods are not simulated. The organ-context CK is an illustrative
injury proxy. No population prevalence, assay sensitivity or specificity has
been validated. The model omits treatments, serial persistence, tissue
histology, malignancy workup, antibody cross-reactivity and most analytical
interference. A negative result does not exclude disease.

Serum and CSF are distinct results. The included CSF panel is an educational
selection and does not imply every component should routinely be ordered.
AQP4 is offered in serum. Lupus anticoagulant is a functional assessment and
requires interpretation alongside other results and possible drug interference.
Antiphospholipid persistence is not established by one encounter. Coeliac
serology depends on gluten exposure and IgA status. Further clinical assessment
and, where appropriate, tissue or other testing remain necessary.

## Sources used for test selection

- [ARUP connective tissue disease testing](https://arupconsult.com/content/connective-tissue-diseases)
- [ARUP inflammatory myopathies](https://arupconsult.com/content/inflammatory-myopathies)
- [ARUP thyroid autoantibodies](https://arupconsult.com/content/thyroiditis-autoimmune)
- [ARUP celiac disease testing](https://arupconsult.com/content/celiac-disease)
- [ARUP autoimmune hepatitis](https://arupconsult.com/content/autoimmune-hepatitis)
- [ARUP antineural antibody testing](https://arupconsult.com/content/autoimmune-neurologic-diseases)
- [ARUP myasthenia gravis](https://arupconsult.com/content/myasthenia-gravis)
- [ARUP anti-GBM disease](https://arupconsult.com/content/antiglomerular-basement-membrane-disease)
- [ARUP diabetes-associated antibodies](https://arupconsult.com/ati/diabetes-associated-autoantibodies)
- [ARUP lupus anticoagulant](https://arupconsult.com/ati/lupus-anticoagulant-reflex-panel)

These references inform assay selection and cautions. The simulated result
distributions are authored for the game and are not derived from patient data.
