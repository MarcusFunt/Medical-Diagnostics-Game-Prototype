"""Versioned educational antibody catalog. Assays are qualitative simulations."""
from types import MappingProxyType

# Analytes are distinct from orderable panels. A target may occur in multiple panels.
GROUPS = {
 "nuclear": ("Nuclear and connective tissue antibodies", (
  ("ana","Antinuclear antibody (HEp-2 IFA)"),("dsdna","Anti-dsDNA"),("sm","Anti-Smith"),
  ("u1rnp","Anti-U1 RNP"),("ro52","Anti-Ro52"),("ro60","Anti-Ro60 (SSA)"),("la","Anti-La (SSB)"))),
 "arthritis": ("Inflammatory arthritis antibodies", (("ccp","Anti-CCP IgG"),("rf","Rheumatoid factor"))),
 "sclerosis": ("Systemic sclerosis antibodies", (("centromere","Anticentromere"),("scl70","Anti-topoisomerase I (Scl-70)"),
  ("rnapiii","Anti-RNA polymerase III"),("pm_scl","Anti-PM/Scl"))),
 "myositis": ("Myositis antibodies", (("jo1","Anti-Jo-1"),("pl7","Anti-PL-7"),("pl12","Anti-PL-12"),
  ("ej","Anti-EJ"),("oj","Anti-OJ"),("mi2","Anti-Mi-2"),("mda5","Anti-MDA5"),("tif1g","Anti-TIF1-gamma"),
  ("nxp2","Anti-NXP2"),("sae","Anti-SAE"),("srp","Anti-SRP"),("hmgcr","Anti-HMGCR"))),
 "vasculitis": ("Vasculitis and basement membrane antibodies", (("pr3","PR3-ANCA IgG"),("mpo","MPO-ANCA IgG"),
  ("gbm","Anti-GBM"))),
 "phospholipid": ("Antiphospholipid antibodies", (("acl_g","Anticardiolipin IgG"),("acl_m","Anticardiolipin IgM"),
  ("b2gp_g","Anti-beta-2 glycoprotein I IgG"),("b2gp_m","Anti-beta-2 glycoprotein I IgM"))),
 "thyroid": ("Thyroid autoantibodies", (("tpo","Anti-thyroid peroxidase"),("tg","Anti-thyroglobulin"),
  ("trab","TSH receptor antibody"))),
 "islet": ("Islet autoantibodies", (("gad65","GAD65 antibody"),("ia2","IA-2 antibody"),("znt8","ZnT8 antibody"),
  ("insulin_ab","Insulin autoantibody"))),
 "adrenal": ("Adrenal autoantibodies", (("cyp21","21-hydroxylase antibody"),)),
 "coeliac": ("Coeliac serology", (("ttg_a","Tissue transglutaminase IgA"),("ttg_g","Tissue transglutaminase IgG"),
  ("ema_a","Endomysial IgA"),("dgp_a","Deamidated gliadin peptide IgA"),("dgp_g","Deamidated gliadin peptide IgG"))),
 "gastric": ("Gastric autoantibodies", (("intrinsic","Intrinsic factor antibody"),("parietal","Gastric parietal cell antibody"))),
 "liver": ("Autoimmune liver antibodies", (("ama","Antimitochondrial antibody"),("ama_m2","AMA-M2"),
  ("sma","Smooth muscle antibody"),("actin","F-actin antibody"),("lkm1","LKM-1 antibody"),
  ("lc1","LC-1 antibody"),("sla","SLA/LP antibody"),("gp210","Anti-gp210"),("sp100","Anti-sp100"))),
 "renal": ("Glomerular antibodies", (("pla2r","PLA2R antibody"),("thsd7a","THSD7A antibody"))),
 "junction": ("Neuromuscular junction antibodies", (("achr","Acetylcholine receptor binding antibody"),
  ("musk","MuSK antibody"),("lrp4","LRP4 antibody"))),
 "neural": ("Neural antibodies, serum", (("nmdar","NMDA receptor IgG"),("lgi1","LGI1 IgG"),("caspr2","CASPR2 IgG"),
  ("gabab","GABA-B receptor IgG"),("ampa","AMPA receptor IgG"),("aqp4","Aquaporin-4 IgG"),
  ("mog","MOG IgG"),("hu","Hu (ANNA-1) antibody"),("yo","Yo (PCA-1) antibody"),("ri","Ri (ANNA-2) antibody"))),
 "skin": ("Blistering disease antibodies", (("dsg1","Desmoglein 1 antibody"),("dsg3","Desmoglein 3 antibody"),
  ("bp180","BP180 antibody"),("bp230","BP230 antibody"))),
}
# GAD65 is shared with the islet panel. CSF is a distinct specimen, never copied
# from serum. Only analytes with a modeled CSF assay are offered.
CSF = ("nmdar","lgi1","caspr2","gabab","ampa","hu","yo","ri","gad65")
LABELS = {k: label for _, rows in GROUPS.values() for k,label in rows}
LABELS.update({"lupus_anticoagulant":"Lupus anticoagulant (functional screen)"})
TARGETS = frozenset(LABELS)
ALL_KEYS = TARGETS | frozenset("csf_"+k for k in CSF)
PANELS = {name: (label, tuple(k for k,_ in rows)) for name,(label,rows) in GROUPS.items()}
PANELS["neural_csf"] = ("Neural antibodies, CSF", tuple("csf_"+k for k in CSF))
PANELS["aps_function"] = ("Lupus anticoagulant testing", ("lupus_anticoagulant",))
# Each individual assay and every panel uses the same patient result.
for key in sorted(ALL_KEYS):
    name = LABELS[key[4:]]+" (CSF)" if key.startswith("csf_") else LABELS[key]
    PANELS["single_"+key] = (name, (key,))
RESULTS = frozenset(("negative","equivocal","positive"))
GROUPS = MappingProxyType(GROUPS)
LABELS = MappingProxyType(LABELS)
PANELS = MappingProxyType(PANELS)
