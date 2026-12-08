"""Sistemas experimentais de cooperação multi-indivíduo.

Os exports são carregados sob demanda para evitar ciclos entre o motor,
a população evolutiva e os adaptadores cooperativos.
"""
from importlib import import_module


_EXPORTS = {
    "CooperativeDecisionCodec": (".codec", "CooperativeDecisionCodec"),
    "CooperativeTeam": (".team", "CooperativeTeam"),
    "DEFAULT_COOPERATIVE_GRID_STEP": (".team", "DEFAULT_COOPERATIVE_GRID_STEP"),
    "ObjectiveClaim": (".team", "ObjectiveClaim"),
    "PayloadGoalAssociation": (".secrecy_gate", "PayloadGoalAssociation"),
    "SharedObjectiveBoard": (".team", "SharedObjectiveBoard"),
    "TeamCommunicationBus": (".team", "TeamCommunicationBus"),
    "TeamMessage": (".team", "TeamMessage"),
    "TeamRole": (".team", "TeamRole"),
    "assess_payload_goal_association": (".secrecy_gate", "assess_payload_goal_association"),
    "quantize_cooperative_payload": (".team", "quantize_cooperative_payload"),
    "RolePerformance": (".roles", "RolePerformance"),
    "RoleSpecializationEvaluator": (".roles", "RoleSpecializationEvaluator"),
    "RoleSpecializationReport": (".roles", "RoleSpecializationReport"),
}

__all__ = list(_EXPORTS)


def __getattr__(name: str):
    try:
        module_name, attribute = _EXPORTS[name]
    except KeyError as exc:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from exc
    value = getattr(import_module(module_name, __name__), attribute)
    globals()[name] = value
    return value
