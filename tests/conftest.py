import os
import sys

# The observer package is not installed into the environment; tests import it
# directly from the source tree, so `src` must be on the module search path.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))