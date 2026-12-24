"""Deterministic composition of bounded, explicitly owned pathology effects.

Components contribute unit-checked changes to additive variables. Derived
variables have exactly one rule and are evaluated after their dependencies.
This is a modelling contract for fictional teaching cases.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from types import MappingProxyType
from typing import Callable, Mapping


@dataclass(frozen=True)
class Variable:
    unit: str
    minimum: float
    maximum: float
    baseline: float | None = None  # None denotes a rule-derived variable.


@dataclass(frozen=True)
class Effect:
    target: str
    unit: str
    change: float  # Change at severity 1, scaled by the selected severity.


@dataclass(frozen=True)
class Component:
    effects: tuple[Effect, ...]


@dataclass(frozen=True)
class Rule:
    target: str
    inputs: tuple[str, ...]
    unit: str
    evaluate: Callable[[Mapping[str, float]], float]


@dataclass(frozen=True)
class Composition:
    values: Mapping[str, float]
    contributions: Mapping[str, tuple[tuple[str, float], ...]]


def _number(value):
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def compose(selection: Mapping[str, float], variables: Mapping[str, Variable],
            components: Mapping[str, Component], rules: tuple[Rule, ...]) -> Composition:
    """Combine selected components, then evaluate derived variables in dependency order.

    Invalid units, duplicate rule ownership, cycles and out-of-range values
    fail closed. Selection and registration order cannot change the result.
    """
    if (not isinstance(selection, Mapping) or not isinstance(variables, Mapping)
            or not isinstance(components, Mapping) or not isinstance(rules, tuple)
            or any(not isinstance(key, str) or not key for key in selection)
            or any(not isinstance(key, str) or not key for key in components)):
        raise ValueError("invalid pathology configuration")
    for name, spec in variables.items():
        if (not isinstance(name, str) or not name or not isinstance(spec, Variable)
                or not isinstance(spec.unit, str) or not spec.unit
                or not _number(spec.minimum) or not _number(spec.maximum)
                or spec.minimum > spec.maximum
                or (spec.baseline is not None and
                    (not _number(spec.baseline) or not spec.minimum <= spec.baseline <= spec.maximum))):
            raise ValueError("invalid pathology variable")

    def checked(name, value):
        spec = variables[name]
        if not _number(value) or not spec.minimum <= value <= spec.maximum:
            raise ValueError("pathology variable outside bounds: " + name)
        return value

    for component in components.values():
        if not isinstance(component, Component):
            raise ValueError("invalid pathology component")
        seen = set()
        for effect in component.effects:
            if (not isinstance(effect, Effect) or effect.target not in variables
                    or effect.target in seen or variables[effect.target].baseline is None
                    or effect.unit != variables[effect.target].unit or not _number(effect.change)):
                raise ValueError("invalid pathology effect")
            seen.add(effect.target)

    derived = {}
    for rule in rules:
        if (not isinstance(rule, Rule) or rule.target not in variables or rule.target in derived
                or variables[rule.target].baseline is not None
                or rule.unit != variables[rule.target].unit or not callable(rule.evaluate)
                or not rule.inputs or len(set(rule.inputs)) != len(rule.inputs)
                or any(name not in variables for name in rule.inputs)):
            raise ValueError("invalid pathology rule")
        derived[rule.target] = rule
    if set(derived) != {name for name, spec in variables.items() if spec.baseline is None}:
        raise ValueError("missing pathology rule")

    contributions = {name: [] for name, spec in variables.items() if spec.baseline is not None}
    for component_id, severity in sorted(selection.items()):
        if component_id not in components or not _number(severity) or not 0 < severity <= 1:
            raise ValueError("invalid pathology selection")
        for effect in components[component_id].effects:
            contributions[effect.target].append((component_id, effect.change * severity))
    values = {name: checked(name, math.fsum([variables[name].baseline] + [v for _, v in effects]))
              for name, effects in contributions.items()}
    pending = dict(derived)
    while pending:
        ready = sorted(name for name, rule in pending.items() if all(key in values for key in rule.inputs))
        if not ready:
            raise ValueError("cyclic pathology rules")
        for name in ready:
            rule = pending.pop(name)
            inputs = MappingProxyType({key: values[key] for key in rule.inputs})
            values[name] = checked(name, rule.evaluate(inputs))
    return Composition(MappingProxyType(values),
                       MappingProxyType({name: tuple(effects) for name, effects in contributions.items()}))
