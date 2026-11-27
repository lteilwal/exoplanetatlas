
# Common schemas
from .common import PaginatedResponse, StatsResponse

# Discovery schemas
from .discovery import DiscoveryBase, DiscoveryRead

# Planet schemas
from .planet import PlanetBase, PlanetSummary, PlanetDetail

# Star schemas
from .star import StarBase, StarSummary, StarDetail

# System schemas
from .system import SystemBase, SystemSummary, SystemDetail

# AI schemas
from .ai import (
    PlanetAISummaryResponse,
    PlanetQARequest,
    PlanetQAResponse,
    AIChatRequest,
    AIChatResponse,
)
# Resolve forward references between schemas
StarDetail.model_rebuild(
    _types_namespace={
        "PlanetSummary": PlanetSummary,
    }
)

SystemDetail.model_rebuild(
    _types_namespace={
        "PlanetSummary": PlanetSummary,
        "StarSummary": StarSummary,
    }
)