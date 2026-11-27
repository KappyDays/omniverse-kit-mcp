"""Bounded controller-event evidence; no controller or scene mutations."""
from __future__ import annotations


class PickPlaceTrace:
    """Keep event endpoints rather than an unbounded per-frame transcript."""

    def __init__(self):
        self.events = {}
        self.last_event = None
        self.dropped_events = 0

    def needs_sample(self, step, event):
        return event != self.last_event or step % 15 == 0

    def record(self, event, sample):
        self.last_event = event
        key = str(event)
        if key not in self.events:
            if len(self.events) >= 16:
                self.dropped_events += 1
                return
            self.events[key] = {"first": sample, "last": sample}
        else:
            self.events[key]["last"] = sample

    def report(self):
        return {
            "source": "controller events, articulation joints and USD link transforms",
            "sample_phase": "before applying the reported action",
            "period_steps": 15,
            "event_limit": 16,
            "truncated": bool(self.dropped_events),
            "events": self.events,
            "independent_physics_evidence": False,
        }


def link_poses(robot_path, description):
    """Read four exact model link paths; never scan the robot subtree."""
    import omni.usd
    from pxr import Usd, UsdGeom

    prefix = "fr3" if str(description).strip().lower() == "fr3" else "panda"
    stage = omni.usd.get_context().get_stage()
    result = {}
    for suffix in ("hand_tcp", "hand", "leftfinger", "rightfinger"):
        path = f"{robot_path}/{prefix}_{suffix}"
        try:
            prim = stage.GetPrimAtPath(path) if stage else None
            if not prim or not prim.IsValid():
                result[suffix] = {"available": False, "path": path}
                continue
            matrix = UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
            position = matrix.ExtractTranslation()
            rotation = matrix.ExtractRotationQuat()
            result[suffix] = {
                "available": True,
                "path": path,
                "position_m": [float(v) for v in position],
                "orientation_wxyz": [float(rotation.GetReal()), *[float(v) for v in rotation.GetImaginary()]],
            }
        except Exception as exc:
            result[suffix] = {"available": False, "path": path, "error": str(exc)[:256]}
    return result
