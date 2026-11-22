"""Temporary branch-only, read-only visual preflight."""
import subprocess
import sys
try:
    import PIL
except ImportError:
    subprocess.run([sys.executable, '-m', 'pip', 'install', 'Pillow==11.3.0'], check=True)
from image_preflight import main
main()
