"""Import the USD-only modules without pretending that omni.ui is available."""

from pathlib import Path
import sys
import types


package = types.ModuleType("twin_foundations_test")
package.__path__ = [
    str(Path(__file__).resolve().parents[2] / "omni" / "mycompany" / "twin_foundations")
]
sys.modules[package.__name__] = package
