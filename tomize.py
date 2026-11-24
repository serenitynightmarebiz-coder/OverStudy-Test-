# musl's loader resolves extension-module symbols in local scope, so grammar
# modules (tree_sitter_cpp etc) cannot see the tree-sitter runtime's exports
# ("ts_current_free: symbol not found"). Preloading the runtime with
# RTLD_GLOBAL makes every grammar importable. Needed for graphify on Alpine.
import ctypes
import glob
import os

_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tree_sitter')
for _lib in glob.glob(os.path.join(_dir, '_binding*.so')):
    try:
        ctypes.CDLL(_lib, mode=ctypes.RTLD_GLOBAL)
    except OSError:
        pass
