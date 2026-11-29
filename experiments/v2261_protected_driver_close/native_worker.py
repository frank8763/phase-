"""Select a new local faithful method worker, never an old closed main path."""
import runpy
from context import C,METHOD,native_authority
native_authority()  # deny before NumPy, SciPy or either numerical worker imports
runpy.run_path(str(C/('worker_psf.py' if METHOD=='PSF' else 'worker_pcbf.py')),run_name='__main__')
