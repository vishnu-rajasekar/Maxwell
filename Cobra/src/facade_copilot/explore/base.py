"""Pluggable Explore: methods are adapters behind one interface.

A *method* turns a design context into one or more *proposals*. Each method
declares, before it runs:

  * its construction rationale and literature basis (why a designer would
    want this strategy);
  * the PANEL system it produces (flat quads, cold-bent quads, developable
    strips ...) -- this selects the acceptance contract its output is judged
    by;
  * the STRUCTURE system (panels on the structural network itself, or a
    separate supporting network);
  * the scenario it is meant for, and the inputs it requires.

Every proposal from every method is judged by the same independent
evaluator (`explore.evaluate`), and compared only under pre-registered
scenario rankings (`explore.ranking`). A method never scores itself.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence

import numpy as np

PANEL_SYSTEMS = ("flat_quad", "flat_circular_quad", "cold_bent_quad", "developable_strip")
STRUCTURE_SYSTEMS = ("panel_network", "separate_network")


@dataclass
class ExploreContext:
    """Everything a method may use. Lengths in mm (model units)."""
    reference: object                       # explore.reference.NurbsReference
    window: tuple                           # (u0, u1, v0, v1) chart window of the study
    design_V: np.ndarray                    # supplied structured grid inside the window (ni, nj, 3)
    outline_sides: Sequence[str] = ("v0",)  # window sides that are the real roof outline
    spacing_mm: float = 2500.0              # target panel width
    supports: Optional[np.ndarray] = None   # declared support points (mm), if any
    features: Dict[str, object] = field(default_factory=dict)   # declared feature curves, openings ...
    notes: List[str] = field(default_factory=list)


@dataclass
class Proposal:
    method: str
    variant: str
    panel_system: str
    structure_system: str
    V: np.ndarray                           # panel vertices (mm), float64
    F: np.ndarray                           # panel faces (quads)
    seed_V: Optional[np.ndarray] = None     # before finishing
    uv: Optional[np.ndarray] = None         # chart coordinates of V, where known
    structure_V: Optional[np.ndarray] = None    # separate supporting network (mm), if any
    structure_E: Optional[np.ndarray] = None
    fixed: Optional[np.ndarray] = None      # vertex indices held during finishing (on the real outline)
    params: Dict[str, object] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)
    finisher: Dict[str, object] = field(default_factory=dict)

    @property
    def id(self):
        return f"{self.method}:{self.variant}"


class LayoutMethod:
    id: str = ""
    name: str = ""
    rationale: str = ""
    references: Sequence[str] = ()
    scenario: str = ""
    panel_system: str = "flat_quad"
    structure_system: str = "panel_network"
    requires: Sequence[str] = ()            # ExploreContext attributes that must be present

    def missing_inputs(self, ctx: ExploreContext) -> List[str]:
        return [r for r in self.requires if getattr(ctx, r, None) is None]

    def propose(self, ctx: ExploreContext, budget: dict) -> List[Proposal]:
        raise NotImplementedError

    def describe(self) -> dict:
        return dict(id=self.id, name=self.name, rationale=self.rationale, references=list(self.references),
                    scenario=self.scenario, panel_system=self.panel_system,
                    structure_system=self.structure_system, requires=list(self.requires))


REGISTRY: Dict[str, LayoutMethod] = {}


def register(cls):
    inst = cls()
    if inst.panel_system not in PANEL_SYSTEMS or inst.structure_system not in STRUCTURE_SYSTEMS:
        raise ValueError(f"{cls.__name__}: unknown panel or structure system")
    REGISTRY[inst.id] = inst
    return cls
