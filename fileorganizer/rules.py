"""Categorias, extensões e preferências compartilhadas."""
import re
from dataclasses import dataclass, field
from pathlib import Path

DEFAULTS = {
    "Imagens": "jpg jpeg png gif webp svg bmp tiff heic ico",
    "Vídeos": "mp4 mkv avi mov webm mpeg wmv",
    "Áudios": "mp3 wav flac aac ogg m4a opus",
    "Documentos": "pdf doc docx txt odt rtf md epub",
    "Planilhas": "xlsx xls csv ods tsv",
    "Apresentações": "ppt pptx odp",
    "Compactados": "zip rar 7z tar gz bz2 xz",
    "Instaladores": "exe msi msix dmg pkg deb rpm apk",
    "Código-fonte": "py js ts html css java c cpp h rs go rb php sh ps1 sql json yaml yml",
    "Outros": "",
}
FALLBACK = "Outros"
MODES = ("category", "extension", "date")
POLICIES = ("skip", "rename", "ask")


def validate_component(name: str) -> None:
    reserved = re.fullmatch(r"CON|PRN|AUX|NUL|COM[0-9¹²³]|LPT[0-9¹²³]|CONIN\$|CONOUT\$",
                            name.split(".")[0].rstrip(), re.I)
    if (not name or len(name) > 100 or name != name.strip() or name.startswith(".")
            or name.endswith(".") or reserved
            or any(c in '<>:"/\\|?*' or ord(c) < 32 for c in name)):
        raise ValueError(f"Nome inválido para pasta: {name!r}.")


@dataclass
class Settings:
    categories: dict[str, list[str]] = field(
        default_factory=lambda: {key: value.split() for key, value in DEFAULTS.items()}
    )
    policy: str = "rename"
    theme: str = "dark"

    def __post_init__(self) -> None:
        if self.policy not in POLICIES or self.theme not in ("dark", "light"):
            raise ValueError("Preferência inválida.")
        if not isinstance(self.categories, dict):
            raise ValueError("As categorias devem estar em um objeto JSON.")
        seen_names: set[str] = set()
        seen_extensions: set[str] = set()
        clean: dict[str, list[str]] = {}
        for name, extensions in self.categories.items():
            validate_component(name)
            if name.casefold() in seen_names or (name.casefold() == "outros" and name != FALLBACK):
                raise ValueError(f"Categoria repetida ou reservada: {name}.")
            if not isinstance(extensions, list):
                raise ValueError(f"Informe uma lista de extensões para {name}.")
            seen_names.add(name.casefold())
            clean[name] = []
            for extension in extensions:
                if not isinstance(extension, str):
                    raise ValueError(f"Extensão inválida em {name}.")
                extension = extension.strip().removeprefix(".").lower()
                if not re.fullmatch(r"[a-z0-9][a-z0-9_+-]{0,31}", extension):
                    raise ValueError(f"Extensão inválida em {name}: {extension!r}.")
                validate_component(extension)
                if extension in seen_extensions:
                    raise ValueError(f"A extensão .{extension} já está em uma categoria.")
                seen_extensions.add(extension)
                clean[name].append(extension)
        clean.setdefault(FALLBACK, [])
        self.categories = clean

    def index(self) -> dict[str, str]:
        return {ext: name for name, extensions in self.categories.items() for ext in extensions}


def extension_of(path: Path) -> str:
    return path.suffix.removeprefix(".").lower()
