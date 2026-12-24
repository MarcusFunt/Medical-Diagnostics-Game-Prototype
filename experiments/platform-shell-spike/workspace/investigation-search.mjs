/** Filter the public offered investigation labels only; never infer or expand
 * hidden model capabilities. Aliases help locate labels, not redefine panels. */
const GROUPS=[
 {id:"all",label:"All investigations"},
 {id:"haematology",label:"Blood and inflammation"},
 {id:"metabolic",label:"Chemistry and acid–base"},
 {id:"cardiorespiratory",label:"Cardiorespiratory"},
 {id:"renal",label:"Kidney and urine"},
 {id:"hepatic",label:"Liver and bilirubin"},
 {id:"endocrine",label:"Hormone markers"},
 {id:"nutrition",label:"Vitamin and metabolic markers"},
 {id:"other",label:"Other"}
];
const definitions={
 cbc:["haematology","cbc fbc complete blood count hemogram haemoglobin hemoglobin"],
 ferritin:["haematology","ferritin iron stores"],iron_studies:["haematology","iron transferrin tsat"],
 soluble_transferrin_receptor:["haematology","stfr soluble transferrin receptor"],crp:["haematology","crp c reactive protein inflammation"],
 chemistry:["metabolic","cmp bmp metabolic panel serum chemistry electrolytes"],abg:["metabolic","abg blood gases arterial gas ph"],
 beta_hydroxybutyrate:["metabolic","bhb ketones beta hydroxybutyrate"],lactate:["metabolic","lactate lactic"],sodium_osmolality:["metabolic","sodium electrolytes serum osmolality osmolarity glucose"],
 chest_xray:["cardiorespiratory","cxr chest xray x ray radiograph"],ecg:["cardiorespiratory","ecg ekg electrocardiogram rhythm"],
 bnp:["cardiorespiratory","bnp natriuretic peptide"],echo_measurements:["cardiorespiratory","echo echocardiography heart cardiac ultrasound written measures"],
 urinalysis:["renal","urinalysis urine dipstick"],prior_creatinine:["renal","historical chart prior creatinine kidney"],urine_sediment:["renal","urine sediment microscopy casts"],
 renal_function:["renal","kidney renal function creatinine urea potassium"],urine_osmolality_sodium:["renal","spot urine sodium osmolality"],
 liver_enzymes:["hepatic","liver enzymes alt ast ggt alp"],bilirubin_fractionation:["hepatic","bilirubin direct indirect"],
 basal_adrenal_markers:["endocrine","cortisol acth adrenal hormone basal"],
 thyroid_function:["endocrine","thyroid tsh free t4 free t3 thyrotropin thyroxine triiodothyronine"],
 nutritional_vitamin_markers:["nutrition","b12 cobalamin folate folic acid vitamin"],
 nutritional_functional_markers:["nutrition","mma methylmalonic acid homocysteine creatinine functional vitamin"]
};
const normalize=value=>value.normalize("NFKD").replace(/\p{Diacritic}/gu,"").toLocaleLowerCase().replace(/[^a-z0-9]+/g," ").trim();
const valid=menu=>{
 if(!Array.isArray(menu))return [];
 const counts=new Map();for(const x of menu)if(x&&typeof x.id==="string"&&x.id.trim())counts.set(x.id,(counts.get(x.id)||0)+1);
 return menu.filter(x=>x&&typeof x.id==="string"&&counts.get(x.id)===1&&typeof x.label==="string"&&x.label.trim());
};
const definition=id=>Object.hasOwn(definitions,id)?definitions[id]:["other",""];
export function investigationGroups(menu){
 const items=valid(menu);return GROUPS.map(g=>({...g,count:g.id==="all"?items.length:items.filter(x=>definition(x.id)[0]===g.id).length})).filter(g=>g.id==="all"||g.count>0);
}
export function filterInvestigations(menu,query="",group="all"){
 if(typeof query!=="string"||!GROUPS.some(g=>g.id===group))return [];
 const tokens=normalize(query).split(/\s+/).filter(Boolean);
 return valid(menu).filter(x=>{const [category,aliases]=definition(x.id);const hay=normalize([x.label,x.id,aliases].join(" "));return (group==="all"||group===category)&&tokens.every(token=>hay.includes(token));});
}
