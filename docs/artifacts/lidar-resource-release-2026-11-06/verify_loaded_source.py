import pathlib
import types
import hashlib
from omni.mycompany.validation_api.services import sensor_service as ss

p = pathlib.Path(ss.__file__)


def shape(c):
    if isinstance(c, types.CodeType):
        return (
            c.co_code.hex(),
            c.co_names,
            c.co_varnames,
            c.co_freevars,
            c.co_cellvars,
            c.co_argcount,
            c.co_kwonlyargcount,
            c.co_flags,
            tuple(shape(x) for x in c.co_consts),
        )
    return c


def find(c, name):
    for x in c.co_consts:
        if isinstance(x, types.CodeType):
            if x.co_name == name:
                return x
            y = find(x, name)
            if y is not None:
                return y


compiled = compile(p.read_bytes(), str(p), "exec", dont_inherit=True)
methods = [
    "__init__",
    "_release_lidar_on_main",
    "_release_cached_lidar_on_main",
    "_attach_on_main",
    "_lidar_get_point_cloud_on_main",
]
freshness = {
    "source_sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
    "methods": {
        n: shape(getattr(ss.SensorService, n).__code__) == shape(find(compiled, n)) for n in methods
    },
    "filename_pairs": {
        n: [getattr(ss.SensorService, n).__code__.co_filename, find(compiled, n).co_filename]
        for n in methods
    },
}
