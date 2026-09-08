"""Learning content and deterministic telemetry policy; no Kit imports."""

from dataclasses import dataclass
import math


@dataclass(frozen=True, slots=True)
class Lesson:
    title: str
    concept: str
    task: str
    evidence: str
    question: str
    answers: tuple[str, str]
    correct: int
    explanation: str


LESSONS = (
    Lesson(
        "01 / The big picture",
        "Digital twin = a representation linked to observations of something real.\n"
        "OpenUSD describes and composes the scene. Omniverse provides tools to build\n"
        "applications around it. Composer is this app; this lab is a Kit extension.",
        "Open the lab, then focus Unit A. Find it in the viewport and Stage tree.",
        "focus",
        "Which part describes the scene and its composition?",
        ("OpenUSD", "The temperature sensor"),
        0,
        "OpenUSD holds scene data. A sensor supplies observations; it is not a scene format.",
    ),
    Lesson(
        "02 / A scene is a tree",
        "A Stage is the composed scene. A Prim is an object at a path.\n"
        "Attributes hold typed values. Xform groups objects and places them in space.",
        "Inspect Housing. Compare its path/type with Unit A's custom temperature attribute.",
        "inspect",
        "What does /World/Lab/Unit_A/Housing identify?",
        ("A separate USD file", "A Prim inside the composed Stage"),
        1,
        "A prim path identifies an object in the scene namespace, not a file on disk.",
    ),
    Lesson(
        "03 / Reuse with References",
        "A Reference composes an asset at a new prim path. Unit A and Unit B\n"
        "can share one asset file while keeping their own placement and settings.",
        "Add Unit B, then toggle the shared service rail. Watch BOTH units change.",
        "reference",
        "Why did both service rails change?",
        ("Both reference the same asset layer", "The extension copied every mesh again"),
        0,
        "References reuse authored scene description. This lab does not enable USD instancing.",
    ),
    Lesson(
        "04 / Try a design Variant",
        "A VariantSet stores named alternatives. Unit A can choose enhanced cooling\n"
        "while Unit B keeps standard cooling, using the same referenced asset.",
        "Choose Enhanced on A. Look for the extra cyan cooling fins above its housing.",
        "variant",
        "Does a Variant automatically predict real cooling performance?",
        ("Yes, selecting it runs a physics solver", "No, it selects authored scene data"),
        1,
        "The fins and capacity label are authored alternatives, not a validated prediction.",
    ),
    Lesson(
        "05 / Connect observations",
        "Geometry alone is not a live twin. An adapter maps observations to USD attributes.\n"
        "Here a SIMULATED sensor drives Unit A's temperature, lamp and thermometer.",
        "Connect, set 90 C, then disconnect and change the source slider. The twin freezes.",
        "telemetry",
        "The source changed while disconnected. Which value is current?",
        (
            "The frozen twin value is still guaranteed current",
            "The twin is stale; inspect sample age",
        ),
        1,
        "Disconnected data is last-known data. This demo has no real sensor or control output.",
    ),
    Lesson(
        "06 / Separate layers, test an idea",
        "Layers hold separate opinions. Here: what-if > telemetry > layout > asset.\n"
        "A stronger authored temperature wins without deleting weaker observations.",
        "Apply the 35 C what-if. Mute it to reveal telemetry, then clear it. Export your lab.",
        "layers",
        "When a stronger layer hides 90 C with 35 C, was 90 C deleted?",
        ("No; the weaker opinion remains", "Yes; composition overwrites the original file"),
        0,
        "Muting or clearing the stronger layer reveals the weaker value. Export keeps the files separate.",
    ),
)


def checked_temperature(value: float) -> float:
    value = float(value)
    if not math.isfinite(value) or not 15.0 <= value <= 100.0:
        raise ValueError("Temperature must be finite and between 15 and 100 C.")
    return value


def temperature_color(value: float) -> tuple[float, float, float]:
    value = checked_temperature(value)
    if value >= 75.0:
        return (0.95, 0.12, 0.06)
    if value >= 60.0:
        return (1.0, 0.58, 0.06)
    return (0.08, 0.8, 0.55)
