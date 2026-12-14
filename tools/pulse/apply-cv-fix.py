from pathlib import Path
import sys
root=Path(sys.argv[1])
def replace(path,old,new,count=1):
    p=root/path; s=p.read_bytes(); crlf=b"\r\n" in s
    s=s.decode().replace("\r\n","\n")
    assert s.count(old)==count,(path,s.count(old),count,old)
    s=s.replace(old,new)
    p.write_bytes(s.replace("\n","\r\n" if crlf else "\n").encode())
proto="src/schema/pulse/engine/bind/Physiology.proto"
replace(proto,"  pulse.cdm.bind.RunningAverageData         CardiacCycleSkinFlow_mL_Per_s                        = 54;","  pulse.cdm.bind.RunningAverageData         CardiacCycleSkinFlow_mL_Per_s                        = 54;\n  optional double                           LastCardiacCycleMeanArterialO2PartialPressure_mmHg   = 55;\n  pulse.cdm.bind.RunningAverageData         CardiacCycleArterialO2PartialPressure_mmHg          = 56;")
pb="src/cpp/engine/io/protobuf/PBPhysiology.cpp"
replace(pb,"    dst.m_LastCardiacCycleMeanArterialCO2PartialPressure_mmHg = src.lastcardiaccyclemeanarterialco2partialpressure_mmhg();","    dst.m_LastCardiacCycleMeanArterialCO2PartialPressure_mmHg = src.lastcardiaccyclemeanarterialco2partialpressure_mmhg();\n    dst.m_LastCardiacCycleMeanArterialO2PartialPressure_mmHg = src.lastcardiaccyclemeanarterialo2partialpressure_mmhg();")
replace(pb,"    PBProperty::Load(src.cardiaccyclearterialco2partialpressure_mmhg(), *dst.m_CardiacCycleArterialCO2PartialPressure_mmHg);","    PBProperty::Load(src.cardiaccyclearterialco2partialpressure_mmhg(), *dst.m_CardiacCycleArterialCO2PartialPressure_mmHg);\n    PBProperty::Load(src.cardiaccyclearterialo2partialpressure_mmhg(), *dst.m_CardiacCycleArterialO2PartialPressure_mmHg);")
replace(pb,"    dst.set_lastcardiaccyclemeanarterialco2partialpressure_mmhg(src.m_LastCardiacCycleMeanArterialCO2PartialPressure_mmHg);","    dst.set_lastcardiaccyclemeanarterialco2partialpressure_mmhg(src.m_LastCardiacCycleMeanArterialCO2PartialPressure_mmHg);\n    dst.set_lastcardiaccyclemeanarterialo2partialpressure_mmhg(src.m_LastCardiacCycleMeanArterialO2PartialPressure_mmHg);")
replace(pb,"    dst.set_allocated_cardiaccyclearterialco2partialpressure_mmhg(PBProperty::Unload(*src.m_CardiacCycleArterialCO2PartialPressure_mmHg));","    dst.set_allocated_cardiaccyclearterialco2partialpressure_mmhg(PBProperty::Unload(*src.m_CardiacCycleArterialCO2PartialPressure_mmHg));\n    dst.set_allocated_cardiaccyclearterialo2partialpressure_mmhg(PBProperty::Unload(*src.m_CardiacCycleArterialO2PartialPressure_mmHg));")
cv="src/cpp/engine/common/system/physiology/CardiovascularModel.cpp"
replace(cv,"    m_CardiacCycleArterialO2PartialPressure_mmHg->Invalidate();\n    m_CardiacCyclePulmonaryCapillariesWedgePressure_mmHg->Invalidate();","    m_CardiacCycleArterialO2PartialPressure_mmHg->Invalidate();\n    m_LastCardiacCycleMeanArterialO2PartialPressure_mmHg = 0.0;\n    m_LastCardiacCycleMeanArterialCO2PartialPressure_mmHg = 0.0;\n    m_CardiacCyclePulmonaryCapillariesWedgePressure_mmHg->Invalidate();")
replace(cv,"    m_LastCardiacCycleMeanArterialCO2PartialPressure_mmHg = 60.0;","    m_LastCardiacCycleMeanArterialCO2PartialPressure_mmHg = 60.0;\n    m_LastCardiacCycleMeanArterialO2PartialPressure_mmHg = 60.0;")
# Keep legacy compatibility policy explicit and fail closed for missing state; do not invent history.
state="src/cpp/engine/io/protobuf/PBState.cpp"
replace(state,"    dst.m_State = EngineState::NotReady;\n    // First Get the substances reset and ready","    dst.m_State = EngineState::NotReady;\n    // Older snapshots omit the O2 accumulator and previous cycle mean.\n    // They cannot support deterministic continuation; regenerate from a patient definition.\n    if (!src.has_cardiovascular() ||\n        !src.cardiovascular().has_cardiaccyclearterialo2partialpressure_mmhg() ||\n        !src.cardiovascular().has_lastcardiaccyclemeanarterialo2partialpressure_mmhg())\n    {\n      dst.Error(\"State missing cardiovascular oxygen history; regenerate patient state\");\n      return false;\n    }\n    // First Get the substances reset and ready")
replace(state,"    PBState::Load(data, dst, config);\n    return true;","    return PBState::Serialize(data, dst, config);",2)
print("Patched four files")
