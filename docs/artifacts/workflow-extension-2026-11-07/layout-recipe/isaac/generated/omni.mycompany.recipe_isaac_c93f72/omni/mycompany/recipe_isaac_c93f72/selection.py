"""Read an existing asset source into a draft; never load or edit the Stage."""
from dataclasses import dataclass
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

from pxr import Sdf

from .config import LayoutConfig


@dataclass(slots=True, frozen=True)
class SelectedSource:
    asset_url: str
    source_kind: str
    source_prim: str


def _require(value, message):
    if not value:
        raise ValueError(message)


def _placement_only(spec):
    return all(prop.name == "xformOpOrder" or prop.name.startswith("xformOp:")
               for prop in spec.properties)


def _empty_inherits(stage, spec):
    editor = spec.inheritPathList
    _require(not editor.deletedItems and not editor.orderedItems,
             "Inherited edits are ambiguous; use an authored USD document")
    for path in editor.GetAppliedItems():
        found = False
        for layer in stage.GetLayerStack():
            item = layer.GetPrimAtPath(path)
            if item:
                found = True
                _require(item.specifier == Sdf.SpecifierClass and not item.properties
                         and not item.nameChildren and set(item.ListInfoKeys()) == {"specifier"},
                         "Inherited content would be lost; use an authored USD document")
        _require(found, "Unresolved inherited content; use an authored USD document")


def _check_local_edits(stage, prim, layers):
    # PrimStack is used only to identify authored opinions, never to resolve
    # list-op metadata by choosing the strongest item.
    external_types = [spec.typeName for spec in prim.GetPrimStack()
                      if spec.layer not in layers and spec.typeName]
    for layer in layers:
        spec = layer.GetPrimAtPath(prim.GetPath())
        if not spec:
            continue
        allowed = {"specifier", "typeName", "references", "payload", "instanceable",
                   "kind", "documentation", "displayName", "hidden", "customData", "inheritPaths"}
        _require(set(spec.ListInfoKeys()) <= allowed and not spec.variantSets,
                 "Variant or composition overrides would be lost; use an authored USD document")
        _require(not spec.typeName or (external_types and spec.typeName == external_types[0]),
                 "Local type override would be lost; use an authored USD document")
        _require(_placement_only(spec),
                 "Asset has local property or material edits; use an authored USD document")
        if spec.HasInfo("inheritPaths"):
            _empty_inherits(stage, spec)
        pending = list(spec.nameChildren.values())
        visited = 0
        while pending:
            child = pending.pop()
            visited += 1
            _require(visited <= 4096, "Too many local overrides; use an authored USD document")
            _require(child.specifier == Sdf.SpecifierOver and not child.properties
                     and set(child.ListInfoKeys()) <= {"specifier"},
                     "Asset has edited descendants; use an authored USD document")
            pending.extend(child.nameChildren.values())
    ancestor = prim.GetParent()
    while ancestor and not ancestor.IsPseudoRoot():
        for layer in layers:
            spec = layer.GetPrimAtPath(ancestor.GetPath())
            if spec:
                _require(_placement_only(spec),
                         "Ancestor properties or materials would be lost; use an authored USD document")
                _require(not any(spec.HasInfo(key) for key in
                                 ("references", "payload", "inheritPaths", "specializes", "variantSelection")),
                         "Ancestor composition is ambiguous; use an authored USD document")
        ancestor = ancestor.GetParent()


def selected_source(stage, paths, *, allow_authored=False):
    """Return the nearest single direct external source, with all checks first.

    Placement transforms are intentionally not copied. Local files require the
    caller's explicit authored-file choice, never an inferred cache exemption.
    """
    _require(stage is not None and len(paths) == 1, "Select exactly one asset or its child")
    path = Sdf.Path(paths[0])
    _require(path.IsAbsolutePath() and path.IsPrimPath(), "Select a prim, not a property")
    prim = stage.GetPrimAtPath(path)
    _require(prim and prim.IsActive() and prim.IsLoaded(), "Selected asset is missing, inactive or unloaded")
    layers = tuple(stage.GetLayerStack())
    arcs = []
    while prim and not prim.IsPseudoRoot():
        for layer in layers:
            spec = layer.GetPrimAtPath(prim.GetPath())
            if spec:
                for field, editor in (("references", spec.referenceList), ("payload", spec.payloadList)):
                    if spec.HasInfo(field):
                        _require(not editor.deletedItems and not editor.orderedItems,
                                 "Edited reference lists are ambiguous; use an authored USD document")
                        items = editor.GetAppliedItems()
                        _require(len(items) == 1, "Select an asset with one external reference or payload")
                        arcs.append((layer, items[0]))
        if arcs:
            break
        prim = prim.GetParent()
    _require(len(arcs) == 1, "Select an asset with one direct external reference or payload")
    layer, arc = arcs[0]
    _require(arc.assetPath and arc.layerOffset == Sdf.LayerOffset(),
             "Internal or time-offset sources cannot become a layout draft")
    _check_local_edits(stage, prim, layers)
    source = Sdf.ComputeAssetPathRelativeToLayer(layer, arc.assetPath)
    parsed = urlsplit(source)
    if parsed.scheme == "file":
        _require(not parsed.netloc and not parsed.query and not parsed.fragment,
                 "Choose an authored local file, not a file URI share")
        source = unquote(parsed.path)
        if re.match(r"^/[A-Za-z]:/", source):
            source = source[1:]
    kind = "catalog" if parsed.scheme == "https" else "authored"
    _require(kind == "catalog" or allow_authored,
             "Confirm 'Use an authored USD file' before selecting a local source; downloaded caches are not authored files")
    config = LayoutConfig(source, source_kind=kind)
    config.validate()
    # Find only an already loaded layer. No FindOrOpen, payload load or reload.
    source_layer = Sdf.Layer.Find(source)
    _require(source_layer is not None and not source_layer.anonymous,
             "Source layer is unavailable; inspect the loaded asset first")
    _require(source_layer not in layers, "Do not compose the active Stage back into itself")
    _require(not source_layer.dirty, "Source has unsaved edits; save an authored document first")
    _require(source_layer.defaultPrim and
             (not arc.primPath or arc.primPath == Sdf.Path("/" + source_layer.defaultPrim)),
             "Source targets a sub-prim or has no default prim; use an authored USD document")
    if kind == "authored":
        source = config.resolve_asset()
        _require(Path(source).is_file(), "Authored source is missing")
    return SelectedSource(source, kind, str(prim.GetPath()))
