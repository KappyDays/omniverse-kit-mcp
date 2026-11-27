"""Inject/restore a controlled invalid annotator name in the owned fixture.
Does not patch SDK functions or change sensor preset, renderer, or thresholds.
Call with ACTION='inject' before a public read, then ACTION='restore'.
"""

import omni.usd
import lidar_resource_acceptance as probe

ACTION = globals()["ACTION"]

prim = omni.usd.get_context().get_stage().GetPrimAtPath("/World/Diagnostic/Lidar")
if ACTION == "inject":
    probe.original_lidar_custom = prim.GetCustomData()
    custom = prim.GetCustomData()
    custom["validation_api"]["annotator"] = "__acceptance_intentional_unknown_annotator__"
    prim.SetCustomData(custom)
elif ACTION == "restore":
    prim.SetCustomData(probe.original_lidar_custom)
else:
    raise ValueError(ACTION)
fault_fixture = {"action": ACTION, "annotator": prim.GetCustomData()["validation_api"]["annotator"]}
