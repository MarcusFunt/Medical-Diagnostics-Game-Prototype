"""Closed public interview vocabulary shared by Python and model gateway."""
import json
from pathlib import Path
from types import MappingProxyType

_RAW=json.loads(Path(__file__).with_name("clinical-dialogue-topics.json").read_text(encoding="utf-8"))
_VOCABULARIES=MappingProxyType({version:tuple(ids) for version,ids in _RAW.items()})
if any(not ids or ids[-1]!="unknown" or len(ids)!=len(set(ids)) for ids in _VOCABULARIES.values()):
    raise ValueError("invalid clinical interview vocabulary")

def topic_vocabulary(model_version=None):
    """Return a fresh list; never expose or accept arbitrary patient facts."""
    return list(_VOCABULARIES.get(model_version,_VOCABULARIES["legacy"]))
