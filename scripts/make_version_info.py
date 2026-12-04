"""Write build/version_info.txt for PyInstaller from nova/__init__.py."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "version_info.txt"

TEMPLATE = """# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={tuple},
    prodvers={tuple},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '040904B0',
        [StringStruct('CompanyName', 'shahnavazpathan'),
         StringStruct('FileDescription', 'Nova PC - local-first Windows assistant'),
         StringStruct('FileVersion', '{version}'),
         StringStruct('InternalName', 'NovaPC'),
         StringStruct('LegalCopyright', 'MIT License'),
         StringStruct('OriginalFilename', 'NovaPC.exe'),
         StringStruct('ProductName', 'Nova PC'),
         StringStruct('ProductVersion', '{version}')])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


def main() -> None:
    init = (ROOT / "nova" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'__version__\s*=\s*"([^"]+)"', init)
    if not match:
        raise SystemExit("could not find __version__ in nova/__init__.py")
    version = match.group(1)
    parts = [int(p) for p in version.split(".")]
    while len(parts) < 4:
        parts.append(0)
    version_tuple = tuple(parts[:4])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        TEMPLATE.format(tuple=version_tuple, version=version), encoding="utf-8"
    )
    print(f"wrote {OUT.relative_to(ROOT)} for {version}")


if __name__ == "__main__":
    main()
