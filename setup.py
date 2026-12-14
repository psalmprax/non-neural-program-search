"""Ship the existing first-use compiler inputs beside top-level Python modules."""
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py


NATIVE_FILES = (
    "xe.c", "dom_b64.h", "dom_bv.h", "dom_dc.h", "dom_il.h",
    "dom_qphase.h", "dom_st.h", "sx.c", "cmx.c",
    "ctxmix.c", "treeval.c", "relkern.c",
)


class BuildPyWithNative(build_py):
    def run(self):
        super().run()
        for name in NATIVE_FILES:
            self.copy_file(str(Path("src") / name), str(Path(self.build_lib) / name))

    def get_outputs(self, include_bytecode=1):
        return super().get_outputs(include_bytecode) + [
            str(Path(self.build_lib) / name) for name in NATIVE_FILES
        ]

    def get_source_files(self):
        return super().get_source_files() + [str(Path("src") / name) for name in NATIVE_FILES]


setup(cmdclass={"build_py": BuildPyWithNative})
