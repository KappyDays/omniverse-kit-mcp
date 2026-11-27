"""Preserve authored navigation regions when creating a different volume."""
from types import SimpleNamespace

import pytest

from omni.mycompany.validation_api.services.navigation_service import NavigationService


class Attr:
    def __init__(self, value=None):
        self.value = value

    def Get(self):
        return self.value

    def Set(self, value):
        self.value = value

    def IsValid(self):
        return True


class Prim:
    def __init__(self, path, kind, key='nav:volume:type'):
        self.path = path
        self.attrs = {key: Attr(kind), 'xformOp:translate': Attr((0, 0, 0)), 'xformOp:scale': Attr((2, 2, 2))}

    def GetTypeName(self):
        return 'NavMeshVolume'

    def GetAttribute(self, key):
        return self.attrs.get(key)

    def GetPath(self):
        return self.path


@pytest.fixture
def scene(monkeypatch):
    import omni.kit.commands
    import omni.usd
    from pxr import Gf
    prims = []
    stage = SimpleNamespace(Traverse=lambda: iter(prims), GetPrimAtPath=lambda path: next(p for p in prims if p.path == path))
    monkeypatch.setattr(omni.usd, 'get_context', lambda: SimpleNamespace(get_stage=lambda: stage))
    monkeypatch.setattr(Gf, 'Vec3d', lambda *v: tuple(v), raising=False)

    def create(name, volume_type):
        assert name == 'CreateNavMeshVolumeCommand'
        prims.insert(0, Prim('/New' + str(len(prims)), 'Include' if volume_type == 0 else 'Exclude'))
        return True, None

    monkeypatch.setattr(omni.kit.commands, 'execute', create)
    return prims


def test_exclude_only_stage_creates_include_without_resizing_exclusions(scene):
    exclusions = [Prim('/PalletA', 'Exclude'), Prim('/PalletB', 'Exclude')]
    scene.extend(exclusions)
    path = NavigationService()._ensure_navmesh_volume(scale=12)
    assert path == '/New2'
    assert scene[0].GetAttribute('nav:volume:type').Get() == 'Include'
    assert scene[0].GetAttribute('xformOp:scale').Get() == (12, 12, 12)
    assert all(p.GetAttribute('xformOp:scale').Get() == (2, 2, 2) for p in exclusions)


@pytest.mark.parametrize('key', ['nav:volume:type', 'nav:volumeType', 'navVolumeType'])
def test_existing_include_is_reused_without_edit(scene, key):
    scene.extend([Prim('/Exclude', 'Exclude'), Prim('/Include', 'Include', key)])
    assert NavigationService()._ensure_navmesh_volume(scale=40) == '/Include'
    assert len(scene) == 2 and scene[1].GetAttribute('xformOp:scale').Get() == (2, 2, 2)


@pytest.mark.asyncio
async def test_exclude_creation_does_not_reuse_origin_volume_and_returns_actual_bounds(scene):
    old = Prim('/OriginalAtOrigin', 'Exclude')
    scene.append(old)
    result = await NavigationService().add_exclude_volume({'center': [3, 4, 1], 'size': [2, 4, 1], 'padding': .2})
    assert result['volume_prim_path'] == '/New1'
    assert result['bbox_min'] == pytest.approx([1.8, 1.8, .3])
    assert result['bbox_max'] == pytest.approx([4.2, 6.2, 1.7])
    assert scene[0].GetAttribute('xformOp:translate').Get() == (3, 4, 1)
    assert old.GetAttribute('xformOp:translate').Get() == (0, 0, 0)
    assert old.GetAttribute('xformOp:scale').Get() == (2, 2, 2)


def test_failed_creation_never_claims_an_existing_volume(scene, monkeypatch):
    import omni.kit.commands
    scene.append(Prim('/Exclude', 'Exclude'))
    monkeypatch.setattr(omni.kit.commands, 'execute', lambda *a, **k: (False, None))
    with pytest.raises(RuntimeError, match='exactly one new Include'):
        NavigationService()._ensure_navmesh_volume()


@pytest.mark.asyncio
async def test_unknown_created_type_is_not_accepted(scene, monkeypatch):
    import omni.kit.commands

    def create(*a, **k):
        scene.append(Prim('/Wrong', 'Include'))
        return True, None

    monkeypatch.setattr(omni.kit.commands, 'execute', create)
    with pytest.raises(RuntimeError, match='exactly one new Exclude'):
        await NavigationService().add_exclude_volume({'center': [0, 0, 0], 'size': [1, 1, 1]})
