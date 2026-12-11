from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from dashboard_app.models import AnalysisContext


@runtime_checkable
class AnalysisModule(Protocol):
    name: str

    def run(self, context: AnalysisContext) -> Any: ...


@dataclass
class AnalysisRegistry:
    modules: dict[str, AnalysisModule] = field(default_factory=dict)

    def register(self, module: AnalysisModule) -> None:
        self.modules[module.name] = module

    def run(self, name: str, context: AnalysisContext) -> Any:
        return self.modules[name].run(context)
