"""Real USD scene dependency and Stage preservation cases in an isolated process."""
import importlib.util
import os
import pytest

spec = importlib.util.spec_from_file_location("bundle", os.environ["WORKFLOW_SCENE_SOURCE"])
bundle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bundle)

@pytest.mark.parametrize("text", [
    '#usda 1.0\n( subLayers = [@https://example.test/layer.usda@] )',
    '#usda 1.0\ndef Xform "Asset" (prepend references = @relative.usda@) {}',
    '#usda 1.0\ndef Xform "Asset" (prepend payload = @C:/local/asset.usda@) {}',
    '#usda 1.0\ndef Shader "M" {\n asset inputs:file = @textures/local.png@\n }',
    '#usda 1.0\ndef Shader "M" {\n asset inputs:file.timeSamples = { 0: @relative.png@ }\n }',
    '#usda 1.0\ndef Shader "M" {\n asset[] inputs:files = [@https://example.test/a.png@, @local.png@]\n }',
])
def test_root_dependencies_refused_before_open(text):
    pytest.importorskip("pxr.Sdf")
    with pytest.raises(ValueError):
        bundle.anonymous_scene(text)


def test_anonymous_scene_preserves_https_dependencies_without_loading():
    pytest.importorskip("pxr.Sdf")
    text = '#usda 1.0\ndef Xform "Asset" (prepend payload = @https://example.test/asset.usd@) {}'
    layer = bundle.anonymous_scene(text)
    assert layer.anonymous
    assert tuple(layer.GetCompositionAssetDependencies()) == ("https://example.test/asset.usd",)


def test_nonempty_or_file_backed_stages_preserved(tmp_path):
    Usd = pytest.importorskip("pxr.Usd")
    Sdf = pytest.importorskip("pxr.Sdf")
    stage = Usd.Stage.CreateInMemory()
    bundle.require_empty_stage(stage)
    stage.DefinePrim("/World", "Xform")
    bundle.require_empty_stage(stage)
    stage.DefinePrim("/World/UserWork", "Xform")
    original = stage.GetRootLayer().ExportToString()
    with pytest.raises(RuntimeError, match="not empty"):
        bundle.require_empty_stage(stage)
    assert original == stage.GetRootLayer().ExportToString()
    stage.RemovePrim("/World/UserWork")
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        stage.OverridePrim("/Selection")
    with pytest.raises(RuntimeError, match="session"):
        bundle.require_empty_stage(stage)
    disk = Usd.Stage.CreateNew(str(tmp_path / "existing.usda"))
    with pytest.raises(RuntimeError, match="current document"):
        bundle.require_empty_stage(disk)
    disk.GetRootLayer().subLayerPaths = [Sdf.Layer.CreateAnonymous().identifier]
    with pytest.raises(RuntimeError):
        bundle.require_empty_stage(disk)


