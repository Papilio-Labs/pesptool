import os
from setuptools import setup

if os.name != "nt":
    # For backward compatibility with py suffix
    scripts = ["pesptool.py"]
    entry_points = {
        "console_scripts": [
            "pesptool=pesptool.__init__:_main",
        ],
    }
else:
    scripts = []
    entry_points = {
        "console_scripts": [
            "pesptool=pesptool.__init__:_main",
            # For backward compatibility with py suffix
            "pesptool.py=pesptool.__init__:_main",
        ],
    }

setup(
    scripts=scripts,
    entry_points=entry_points,
)
