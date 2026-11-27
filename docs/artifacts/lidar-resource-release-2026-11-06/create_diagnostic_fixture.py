"""Controlled primitive scan fixture; no robot substitution. Inject OUTPUT_DIR."""

import omni.usd
from pxr import UsdGeom, UsdLux, UsdRender, Gf, Sdf

stage = omni.usd.get_context().get_stage()
UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
UsdGeom.SetStageMetersPerUnit(stage, 1.0)
UsdGeom.Xform.Define(stage, "/World/Diagnostic")
for name, position in [
    ("Front", (3, 0, 1.15)),
    ("Back", (-3, 0, 1.15)),
    ("Left", (0, 3, 1.15)),
    ("Right", (0, -3, 1.15)),
]:
    cube = UsdGeom.Cube.Define(stage, "/World/Targets/" + name)
    cube.CreateSizeAttr(2.0)
    UsdGeom.Xformable(cube).AddTranslateOp().Set(Gf.Vec3d(*position))
light = UsdLux.DomeLight.Define(stage, "/World/Light")
light.CreateIntensityAttr(1200.0)
product = UsdRender.Product.Define(stage, "/World/Shared/PreauthLidarProduct")
product.CreateResolutionAttr(Gf.Vec2i(128, 128))
product.CreateProductTypeAttr("raster")
product.CreateCameraRel().SetTargets([Sdf.Path("/World/Diagnostic/Lidar")])
settings = UsdRender.Settings.Get(stage, "/Render/OmniverseGlobalRenderSettings")
settings.GetProductsRel().AddTarget(product.GetPath())
fixture = {
    "sensor_path": "/World/Diagnostic/Lidar",
    "preauth_product": str(product.GetPath()),
    "preauth_camera": [str(x) for x in product.GetCameraRel().GetTargets()],
}
