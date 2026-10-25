import sys

# Ensure lowercase alias for backward compatibility across test suites
sys.modules.setdefault("nightwire", sys.modules[__name__])

__version__ = "2.0.0"
__app_name__ = "NIGHTWIRE OMEGA"
