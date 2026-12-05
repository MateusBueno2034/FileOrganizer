"""Cria a pasta portátil, o ZIP de distribuição e seu SHA-256."""
import hashlib
import os
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import tomllib
from importlib.metadata import distribution
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
NAME = "FileOrganizer"
ICON = ROOT / "fileorganizer" / "gui" / "assets" / "fileorganizer.ico"
PYTHON_VERSION = (3, 14, 3)


def copy_notices(output: Path) -> None:
    notices = output / "Licencas"
    shutil.copytree(ROOT / "scripts" / "licenses", notices, dirs_exist_ok=True)
    python = Path(sys.base_prefix)
    shutil.copyfile(ROOT / "LICENSE", output / "LICENSE")
    shutil.copyfile(python / "LICENSE.txt", notices / "CPython.txt")
    shutil.copyfile(python / "tcl" / "tk8.6" / "license.terms", notices / "Tk.txt")
    for package in ("customtkinter", "darkdetect", "packaging", "pyinstaller"):
        metadata = distribution(package)
        for record in metadata.files or ():
            if record.name.startswith(("LICENSE", "COPYING")) and ".dist-info/" in record.as_posix():
                shutil.copyfile(metadata.locate_file(record), notices / f"{package}-{record.name}")
    (notices / "Roboto.txt").write_text(
        "Roboto Regular e Roboto Medium, versão 2.137\n"
        "Copyright 2011 Google Inc. All Rights Reserved.\n"
        "Apache License, Version 2.0. Consulte packaging-LICENSE.APACHE nesta pasta.\n",
        encoding="utf-8",
    )


def main() -> None:
    if sysconfig.get_platform() != "win-amd64" or sys.version_info[:3] != PYTHON_VERSION:
        raise SystemExit("Execute este build no Windows com CPython 3.14.3 x64, versão dos avisos de terceiros.")
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    DIST.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".build-", dir=DIST) as temporary:
        work = Path(temporary)
        subprocess.run([
            sys.executable, "-m", "PyInstaller",
            "--noconfirm", "--onedir", "--windowed", "--noupx", "--name", NAME,
            "--icon", str(ICON), "--add-data", f"{ICON}{os.pathsep}fileorganizer/gui/assets",
            "--collect-data", "customtkinter", "--paths", str(ROOT),
            "--specpath", str(work), "--workpath", str(work / "work"), "--distpath", str(DIST),
            str(ROOT / "scripts" / "windows_launcher.pyw"),
        ], cwd=ROOT, check=True)
    bundle = DIST / NAME
    for metadata_file in bundle.rglob(".DS_Store"):
        metadata_file.unlink()
    copy_notices(bundle)
    (bundle / "LEIA-ME.txt").write_text(
        f"{NAME} {version} | Windows x64\n\n"
        "Extraia todo o ZIP e dê dois cliques em FileOrganizer.exe.\n"
        "Mantenha a pasta _internal ao lado do executável.\n\n"
        "Para criar um atalho na área de trabalho, clique com o botão direito no\n"
        "executável e use Enviar para > Área de trabalho (criar atalho). No\n"
        "Windows 11, a opção fica em Mostrar mais opções.\n",
        encoding="utf-8-sig",
    )
    archive = DIST / f"{NAME}-{version}-windows-x64.zip"
    with ZipFile(archive, "w", compression=ZIP_DEFLATED, compresslevel=6) as zip_file:
        for path in sorted(bundle.rglob("*")):
            if path.is_file():
                zip_file.write(path, path.relative_to(DIST))
    with archive.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{checksum}  {archive.name}\n", encoding="ascii")
    print(f"Executável: {bundle / (NAME + '.exe')}\nDistribuição: {archive}\nSHA-256: {checksum}")


if __name__ == "__main__":
    main()
