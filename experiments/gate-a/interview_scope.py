"""Conservative subject partition for bounded fictional patient interviews.

This is not a general natural-language parser. The authored case models have
no other-person health histories. Do not equate relatives' requested symptoms
with the patient's symptoms. Unclear continuation goes to unknown until a
clear patient-referent clause resets the scope.
"""
from __future__ import annotations
import re

_RELATION=(r"(?:mother|father|parents?|mom|mum|dad|siblings?|brother|sister|"
           r"grandparents?|grandmother|grandfather|aunt|uncle|cousin|children|child|son|daughter|"
           r"partner|spouse|wife|husband|friend|relatives?)")
_OTHER=re.compile(r"\bfamily\s+(?:history|members?)\b|\b(?:your|their|his|her|my)\s+(?:family|"+_RELATION+r")\b|"
                  r"\b(?:anyone|someone|somebody)\s+in\s+(?:your|the)\s+family\b|\b(?:his|her|their)\s+(?:symptoms?|urine|skin|weight|temperature|cough|fever)\b",re.I)
_SELF=re.compile(r"\b(?:you yourself|you personally|your own|what about you)\b|\b(?:have|do|did|are|were|can|could|would)\s+you\b",re.I)


def partition(parts):
    """Return patient-directed and other/ambiguous fragments in original order."""
    allowed=[];blocked=[];other_scope=False
    for part in parts:
        if _OTHER.search(part):
            other_scope=True
        elif _SELF.search(part):
            other_scope=False
        (blocked if other_scope else allowed).append(part)
    return allowed,blocked
