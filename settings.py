"""Caminhos desta máquina: lê o .env e, sem ele, usa as pastas do projeto."""

import os
import winreg
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load():
    values = {
        "PCSX2_EXE": r"C:\Program Files\PCSX2\pcsx2-qt.exe",
        "BIOS_DIR": str(ROOT / "bios"),
        "PS2_GAMES_DIR": str(ROOT / "jogos"),
    }
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.partition("=")
            value = value.strip().strip('"')
            if sep and value and not key.lstrip().startswith("#"):
                values[key.strip()] = value
    return {key: Path(value) for key, value in values.items()}


def pcsx2_data_dir(exe):
    """Pasta de dados do PCSX2: a do programa em modo portátil, senão Documentos\\PCSX2."""
    if any((exe.parent / name).exists() for name in ("portable.txt", "portable.ini")):
        return exe.parent
    # Pelo registo, porque os Documentos podem estar no OneDrive ou noutro disco.
    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
    ) as key:
        documents = winreg.QueryValueEx(key, "Personal")[0]
    return Path(os.path.expandvars(documents)) / "PCSX2"
