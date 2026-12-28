"""Version-pinned adult CSF case population."""
import csf_cases as cases

VERSION="adult-csf-assessment-v1"
AGE_RANGE=(18,90)
def profile(seed):
    import whole_body_cases as whole
    record=cases.profile_data(seed)
    base=whole.profile(seed,whole.VERSION_V11)
    return {"age":base["age"],"sex":base["sex"],"variation":base["variation"],
            "pathologies":{record["id"]:round(.78+.22*cases.draw(seed,"severity"),6)},
            "phenotype":record}

def trajectory(model,time_ms):
    return {"csf_"+k:v for k,v in cases.state(model["seed"],model["phenotype"],time_ms).items()}

def symptom_report(model):
    sign=model["phenotype"]["sign"]
    message={
      "meningism":"My head has been painful and bright light makes it worse.",
      "encephalopathy":"I have been having trouble remembering recent things.",
      "demyelination":"My vision in one eye has changed.",
      "areflexia":"My legs have become weak and walking is harder.",
      "thunderclap":"The headache came on very suddenly and was severe.",
      "papilloedema":"I have been having headaches and brief changes in vision.",
      "multifocal":"I have noticed weakness and changes in my face.",
      "normal":"I have not noticed a clear new neurological symptom.",
    }[sign]
    return {"presenting":message,"csf_symptoms":message,"fatigue":"I have felt unusually tired." if sign!="normal" else "My energy seems usual.",
            "onset":"The symptoms began recently." if sign!="normal" else "There has been no clear onset.",
            "unknown":"I am not sure what you mean."}
