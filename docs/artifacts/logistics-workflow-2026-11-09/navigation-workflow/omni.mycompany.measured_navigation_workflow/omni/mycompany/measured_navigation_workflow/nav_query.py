from __future__ import annotations
from typing import Sequence

def _make_nav_agent_desc(agent_radius: float, agent_height: float):
    """Build Isaac Sim 6.0 NavAgentDesc, falling back to old signatures.

    Isaac Sim 6.0 removed ``agent_radius`` / ``agent_height`` keyword args
    from ``INavMesh.query_shortest_path`` and expects a ``NavAgentDesc``
    positional argument instead.
    """
    try:
        import omni.anim.navigation.core as nav  # lazy
        desc = nav.NavAgentDesc()
    except Exception:  # noqa: BLE001 - old Kit or unavailable binding
        return None

    if hasattr(desc, "radius"):
        desc.radius = float(agent_radius)
    if hasattr(desc, "height"):
        desc.height = float(agent_height)
    return desc

def _query_shortest_path(
    mesh,
    start: Sequence[float],
    end: Sequence[float],
    *,
    agent_radius: float,
    agent_height: float,
    straighten: bool,
):
    import carb  # lazy

    start_pos = carb.Float3(*start)
    end_pos = carb.Float3(*end)
    agent = _make_nav_agent_desc(agent_radius, agent_height)
    if agent is not None:
        try:
            import numpy as np  # lazy
            return mesh.query_shortest_path(
                start_pos, end_pos, agent, np.array([], dtype=np.float32),
                bool(straighten),
            )
        except TypeError:
            # Older Kit builds keep the radius/height keyword surface.
            pass

    return mesh.query_shortest_path(
        start_pos, end_pos,
        agent_radius=float(agent_radius),
        agent_height=float(agent_height),
        straighten=bool(straighten),
    )
