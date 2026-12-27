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
           r"partner|spouse|wife|husband|friend|relatives?|roommates?|housemates?|flatmates?|coworkers?|co-workers?|colleagues?|classmates?|neighbou?rs?)")
_OTHER=re.compile(r"\bfamily\s+(?:history|members?)\b|\b(?:your|their|his|her|my)\s+(?:family|"+_RELATION+r")\b|"
                  r"\b(?:anyone|someone|somebody)\s+in\s+(?:your|the)\s+family\b|\b(?:his|her|their)\s+(?:symptoms?|urine|skin|weight|temperature|cough|fever)\b",re.I)
# Explicit third-person subjects do not become the patient's symptoms. Keep
# patient-directed exposure questions separate from the other person's records.
_OTHER_SUBJECT=re.compile(r"^\s*(?:(?:has|have|had|does|do|did|is|are|was|were|can|could)\s+"
                          r"(?:(?:he|she|they)\b|(?:anyone|someone|somebody)\s+(?:else\b|(?:in|at)\s+(?:your|the)\s+(?:household|home|school|work)\b|around\s+you\b))|"
                          r"(?:he|she|they)\s+(?:has|have|had|is|are|was|were|does|do|did)\b)",re.I)
_SELF=re.compile(r"\b(?:you yourself|you personally|your own|what about you)\b|\b(?:have|do|did|are|were|can|could|would)\s+you\b",re.I)


_PATIENT_CONTACT=re.compile(r"\b(?:have|had|did|were|are|has)\s+you\b.{0,60}\b"
                             r"(?:contact\s+with|exposed\s+to|been\s+(?:around|near|with)|(?:spent|spend)\s+time\s+(?:with|around))\s+"
                             r"(?:anyone|someone|somebody|people|a\s+(?:sick\s+)?person|your\s+"+_RELATION+r")\b",re.I)


def patient_contact(part):
    """Explicit own exposure question; contact's symptom is not the patient's."""
    return bool(_PATIENT_CONTACT.search(part))


def partition(parts):
    """Return patient-directed and other/ambiguous fragments in original order."""
    allowed=[];blocked=[];other_scope=False
    for part in parts:
        if patient_contact(part) and not _OTHER_SUBJECT.search(part):
            other_scope=False
        elif _OTHER.search(part) or _OTHER_SUBJECT.search(part):
            other_scope=True
        elif _SELF.search(part):
            other_scope=False
        (blocked if other_scope else allowed).append(part)
    return allowed,blocked
