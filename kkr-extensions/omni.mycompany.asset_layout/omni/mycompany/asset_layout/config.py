"""Pure-Python layout configuration shared by Kit and offline workflow creation."""

from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path, PureWindowsPath
import re
import uuid
from urllib.parse import urlsplit


@dataclass(slots=True, frozen=True)
class LayoutConfig:
    asset_url: str
    rows: int = 2
    columns: int = 3
    gap_x_m: float = 0.5
    gap_y_m: float = 0.5
    yaw_deg: float = 0.0
    origin_x_m: float = 0.0
    origin_y_m: float = 0.0
    ground_z_m: float = 0.0
    preview_light: bool = True
    source_kind: str = "catalog"

    def validate(self):
        if not isinstance(self.asset_url, str):
            raise ValueError("asset_url must be a string")
        if self.source_kind == "catalog":
            url = urlsplit(self.asset_url)
            if (url.scheme != "https" or not url.netloc or url.username or url.password
                    or not url.path.lower().endswith((".usd", ".usda", ".usdc"))):
                raise ValueError("Use a full HTTPS USD asset URL from the asset catalog")
        elif self.source_kind == "authored":
            path = Path(self.asset_url)
            if (not path.is_absolute() or path.suffix.lower() not in (".usd", ".usda", ".usdc")
                    or PureWindowsPath(self.asset_url).drive.startswith("\\\\")
                    or any(ord(c) < 32 for c in self.asset_url)):
                raise ValueError("Choose an absolute local authored USD file, not a URI, share or cache substitute")
        else:
            raise ValueError("source_kind must be catalog or authored")
        for name in ("rows", "columns"):
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        if self.rows * self.columns > 100:
            raise ValueError("At most 100 instances per layout")
        for name in ("gap_x_m", "gap_y_m", "yaw_deg", "origin_x_m", "origin_y_m", "ground_z_m"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"{name} must be finite")
        if min(self.gap_x_m, self.gap_y_m) < 0:
            raise ValueError("Gaps must be nonnegative")
        if type(self.preview_light) is not bool:
            raise ValueError("preview_light must be boolean")

    def resolve_asset(self):
        """Build-time access check; missing source files must not prevent recovery/cleanup."""
        self.validate()
        if self.source_kind == "catalog":
            return self.asset_url
        path = Path(self.asset_url)
        for part in (path, *path.parents):
            if part.is_symlink() or part.is_junction():
                raise ValueError("Authored asset path must not traverse a symlink or junction")
        if not path.is_file():
            raise ValueError("Authored USD source is missing or is not a regular file")
        return path.resolve(strict=True).as_posix()


def _read_bytes(path):
    with Path(path).open("rb") as stream:
        return stream.read(262145)


def _parse_json(raw):
    """Decode one bounded configuration, rejecting duplicate keys and invalid fields."""
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate configuration key: {key}")
            result[key] = value
        return result

    def invalid(value):
        raise ValueError(f"Non-finite JSON value: {value}")

    if len(raw) > 262144:
        raise ValueError("Configuration exceeds 256 KiB")
    values = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique, parse_constant=invalid)
    if not isinstance(values, dict):
        raise ValueError("Configuration must be a JSON object")
    return values


def read_config(path):
    return parse_config(_read_bytes(path))


def parse_config(raw):
    """Validate UTF-8 recipe bytes without creating an input file."""
    values = _parse_json(raw)
    try:
        config = LayoutConfig(**values)
    except TypeError as exc:
        raise ValueError(f"Invalid layout configuration fields: {exc}") from exc
    config.validate()
    return config


@dataclass(slots=True, frozen=True)
class LayoutGroup:
    name: str
    layout: LayoutConfig


@dataclass(slots=True, frozen=True)
class AssemblyConfig:
    groups: tuple[LayoutGroup, ...]

    def with_group(self, group, index=None):
        groups = list(self.groups)
        if index is None:
            groups.append(group)
        else:
            self._check_index(index)
            groups[index] = group
        result = AssemblyConfig(tuple(groups))
        result.validate()
        return result

    def without_group(self, index):
        self._check_index(index)
        result = AssemblyConfig(self.groups[:index] + self.groups[index + 1:])
        result.validate()
        return result

    def _check_index(self, index):
        if type(index) is not int or not 0 <= index < len(self.groups):
            raise ValueError("Choose an existing group")

    def validate(self):
        if not 1 <= len(self.groups) <= 20:
            raise ValueError("Use 1-20 named layout groups")
        names, total = set(), 0
        for group in self.groups:
            if not isinstance(group.name, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,47}", group.name):
                raise ValueError("Group names must be lowercase identifiers, 1-48 characters")
            if group.name in names:
                raise ValueError(f"Duplicate group name: {group.name}")
            names.add(group.name)
            group.layout.validate()
            total += group.layout.rows * group.layout.columns
        if total > 100:
            raise ValueError("At most 100 total instances per assembly")


def assembly_config(values):
    if not isinstance(values, dict) or set(values) != {"groups"} or not isinstance(values["groups"], list):
        raise ValueError("Assembly configuration requires only a groups array")
    groups = []
    for item in values["groups"]:
        if not isinstance(item, dict) or set(item) != {"name", "layout"} or not isinstance(item["layout"], dict):
            raise ValueError("Each group requires name and layout fields")
        try:
            groups.append(LayoutGroup(item["name"], LayoutConfig(**item["layout"])))
        except TypeError as exc:
            raise ValueError(f"Invalid group layout fields: {exc}") from exc
    config = AssemblyConfig(tuple(groups))
    config.validate()
    return config


def read_assembly(path):
    return parse_assembly(_read_bytes(path))


def parse_assembly(raw):
    return assembly_config(_parse_json(raw))


def save_assembly_recipe(config, directory):
    return _save_recipe(config, directory)


def save_layout_recipe(config, directory):
    return _save_recipe(config, directory)


def _save_recipe(config, directory):
    """Save an exclusive new recipe without loading or changing any Stage."""
    config.validate()
    parent = Path(directory).expanduser()
    if not parent.is_absolute():
        raise ValueError("Choose an absolute output folder")
    parent.mkdir(parents=True, exist_ok=True)
    path = parent / ("recipe-" + uuid.uuid4().hex[:12] + ".json")
    payload = json.dumps(asdict(config), indent=2, allow_nan=False) + "\n"
    with path.open("x", encoding="utf-8") as stream:
        stream.write(payload)
    return str(path)
