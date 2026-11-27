"""Pydantic models for Physics REST endpoints (Phase F)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PhysicsOverlapReportRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prim_path: str = Field(min_length=1)
    against_prim_paths: list[str] = Field(min_length=1, max_length=16)
    max_hits: int = Field(default=256, ge=1, le=4096, strict=True)


class PhysicsObserveInteractionRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    body_prim_path: str = Field(min_length=1)
    actor_root_prim_path: str = Field(min_length=1)
    duration_s: float = Field(default=5.0, gt=0, le=120)
    timeout_s: float = Field(default=30.0, gt=0, le=300)
    direction: list[float] = Field(default=[1.0, 0.0, 0.0], min_length=3, max_length=3)
    min_displacement_m: float = Field(default=0.0, ge=0)
    max_lateral_drift_m: float | None = Field(default=None, ge=0)
    min_contact_force_n: float = Field(default=0.01, ge=0)
    max_contact_force_n: float | None = Field(default=None, ge=0)
    max_final_speed_mps: float | None = Field(default=None, ge=0)
    max_samples: int = Field(default=600, ge=2, le=12000, strict=True)


class PhysicsApplyRigidBodyRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prim_path: str = Field(description="Target prim for rigid body + mass API.")
    mass: float = Field(default=1.0, ge=0.0)
    dynamic: bool = Field(default=True, description="False = kinematic / static.")


class PhysicsApplyColliderRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prim_path: str
    approximation: Literal[
        "convexHull", "triangleMesh", "sdf", "box", "sphere", "none",
        "convexDecomposition", "meshSimplification", "boundingCube", "boundingSphere",
    ] = "convexHull"


class PhysicsApplyMaterialRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prim_path: str = Field(description="Prim to bind the physics material to.")
    friction: float = Field(default=0.5, ge=0.0)
    restitution: float = Field(default=0.0, ge=0.0, le=1.0)
    density: float = Field(default=1000.0, ge=0.0)
    material_name: str | None = None


class PhysicsCreateJointRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    joint_type: Literal["Fixed", "Revolute", "Prismatic", "Spherical"]
    body_a: str
    body_b: str
    anchor: list[float] = Field(default=[0.0, 0.0, 0.0], min_length=3, max_length=3)
    axis: list[float] = Field(default=[0.0, 0.0, 1.0], min_length=3, max_length=3)
    joint_prim_path: str | None = None


class PhysicsSetJointDriveRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    joint_prim_path: str = Field(description="Existing joint prim to drive.")
    drive_type: Literal["linear", "angular"] = "angular"
    target_position: float = 0.0
    target_velocity: float = 0.0
    stiffness: float = Field(default=0.0, ge=0.0)
    damping: float = Field(default=0.0, ge=0.0)
    max_force: float | None = Field(default=None, ge=0.0)


class PhysicsSetSceneRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    gravity: list[float] = Field(
        default=[0.0, 0.0, -9.81], min_length=3, max_length=3,
    )
    timestep: float = Field(default=1.0 / 60.0, gt=0.0, le=1.0)
    solver_iter_pos: int = Field(default=4, ge=1, le=255)
    solver_iter_vel: int = Field(default=1, ge=0, le=255)
    scene_prim_path: str = "/World/PhysicsScene"


class PhysicsVisualizeRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["collision", "joint", "mass", "off"]
