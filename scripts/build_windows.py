"""Build the Windows executable and portable release ZIP."""

from hashlib import file_digest
from importlib.metadata import distribution
from pathlib import Path
import platform
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
VERSION = runpy.run_path(str(ROOT / "game" / "__init__.py"))["__version__"]
EXE_NAME = "Lantern Leaf Cafe.exe"
PRODUCT_NAME = "Lantern Leaf Café"


def version_resource():
    from PyInstaller.utils.win32.versioninfo import (
        FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo,
    )

    numbers = (*map(int, VERSION.split(".")), 0)
    return VSVersionInfo(
        ffi=FixedFileInfo(filevers=numbers, prodvers=numbers, mask=0x3F, OS=0x40004, fileType=1),
        kids=[
            StringFileInfo([StringTable("040904B0", [
                StringStruct("FileDescription", PRODUCT_NAME),
                StringStruct("FileVersion", VERSION),
                StringStruct("InternalName", "Lantern Leaf Cafe"),
                StringStruct("OriginalFilename", EXE_NAME),
                StringStruct("ProductName", PRODUCT_NAME),
                StringStruct("ProductVersion", VERSION),
            ])]),
            VarFileInfo([VarStruct("Translation", [1033, 1200])]),
        ],
    )


def main():
    if sys.platform != "win32" or platform.machine() != "AMD64" or sys.version_info[:2] != (3, 12):
        raise SystemExit("Build on 64-bit Windows using Python 3.12.")

    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    zip_name = f"Lantern-Leaf-Cafe-v{VERSION}-Windows-x64.zip"
    zip_path = dist / zip_name
    pygame = distribution("pygame")
    pyinstaller = distribution("pyinstaller")
    notices = {
        "Project-MIT.txt": ROOT / "LICENSE",
        "Asset-rights.md": ROOT / "ASSET-LICENSES.md",
        "Fredoka-OFL.txt": ROOT / "assets" / "fonts" / "Fredoka-OFL.txt",
        "Python-LICENSE.txt": Path(sys.base_prefix) / "LICENSE.txt",
        "Pygame-LGPL.txt": pygame.locate_file("pygame/docs/generated/LGPL.txt"),
        "Pygame-dependencies.txt": ROOT / "scripts" / "pygame-dependencies.txt",
        "PyInstaller-COPYING.txt": pyinstaller.locate_file(
            f"pyinstaller-{pyinstaller.version}.dist-info/licenses/COPYING.txt"
        ),
        "GNU-GPL-3.0.txt": ROOT / "scripts" / "GNU-GPL-3.0.txt",
    }
    for notice in notices.values():
        if not notice.is_file():
            raise SystemExit(f"Missing license notice: {notice}")

    with TemporaryDirectory(prefix="lantern-leaf-build-") as directory:
        temp = Path(directory)
        version_file = temp / "version.txt"
        version_file.write_text(str(version_resource()), encoding="utf-8")
        subprocess.run([
            sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed", "--noupx",
            "--name", Path(EXE_NAME).stem, "--icon", str(ROOT / "assets" / "icon.ico"),
            "--version-file", str(version_file),
            "--add-data", f"{ROOT / 'assets'}:assets",
            "--add-data", f"{ROOT / 'settings.toml'}:.", "--add-data", f"{ROOT / 'theme.toml'}:.",
            "--specpath", str(temp), "--workpath", str(temp / "work"), "--distpath", str(temp / "dist"),
            str(ROOT / "main.py"),
        ], cwd=ROOT, check=True)

        exe = temp / "dist" / EXE_NAME
        archive_path = temp / zip_name
        readme = (ROOT / "scripts" / "windows-readme.txt").read_text(encoding="utf-8")
        with ZipFile(archive_path, "w", compression=ZIP_DEFLATED) as archive:
            archive.write(exe, EXE_NAME)
            archive.writestr("README.txt", readme.replace("{version}", VERSION))
            for name, notice in notices.items():
                archive.write(notice, f"licenses/{name}")
        shutil.copy2(exe, dist / EXE_NAME)
        shutil.copy2(archive_path, zip_path)

    with zip_path.open("rb") as file:
        checksum = file_digest(file, "sha256").hexdigest()
    zip_path.with_suffix(".zip.sha256").write_text(f"{checksum}  {zip_name}\n", encoding="ascii")
    print(f"Release package: {zip_path}")


if __name__ == "__main__":
    main()
