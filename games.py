"""Encontra os jogos de PS2 e identifica-os como o PCSX2 (serial e CRC).

Uso: python games.py [pasta ou imagem]   (escreve JSON; sem caminho, usa o PS2_GAMES_DIR)
"""

import array
import json
import re
import sys
from pathlib import Path

import settings

EXTENSIONS = {".iso", ".bin", ".chd", ".cso", ".zso", ".gz"}
MIN_SIZE = 50 * 1024 * 1024  # Deixa de fora BIOS e outros ficheiros pequenos.

# Para as imagens comprimidas, que não dá para ler aqui. Nos .iso o CRC é calculado.
JUNIOR_GAMES = {
    "SCUS-97596_ACBAE08C": "Buzz! Junior Jungle Party",
    "SCUS-97597_60E1F7BB": "Buzz! Junior RoboJam",
    "SCES-55210_BE06F4E1": "Buzz! Junior Ace Racers",
    "SCES-54625_12C7B27E": "Buzz! Junior Monster Rumble",
    "SCES-54749_869259A9": "Buzz! Junior Dino Den",
}
JUNIOR_SERIALS = {key.split("_")[0] for key in JUNIOR_GAMES}


def _read(f, layout, lba, size):
    """Lê `size` bytes a partir do sector `lba`."""
    sector, offset = layout
    if sector == 2048:
        f.seek(lba * 2048)
        return f.read(size)
    data = bytearray()
    while len(data) < size:
        f.seek(lba * sector + offset)
        block = f.read(2048)
        if not block:
            break
        data += block
        lba += 1
    return bytes(data[:size])


def _files(f, layout):
    """Ficheiros da raiz do disco (ISO 9660): nome -> (sector, tamanho)."""
    volume = _read(f, layout, 16, 2048)
    root = volume[156:190]
    data = _read(f, layout, int.from_bytes(root[2:6], "little"), int.from_bytes(root[10:14], "little"))
    files, pos = {}, 0
    while pos < len(data):
        length = data[pos]
        if not length:  # Os registos não atravessam sectores.
            pos = (pos // 2048 + 1) * 2048
            continue
        record = data[pos:pos + length]
        name = record[33:33 + record[32]].decode("ascii", "replace").split(";")[0].upper()
        files[name] = (int.from_bytes(record[2:6], "little"), int.from_bytes(record[10:14], "little"))
        pos += length
    return files


def identify(path):
    """'<serial>_<CRC>' como nas gamesettings do PCSX2, ou None se não der para ler."""
    try:
        with open(path, "rb") as f:
            for layout in ((2048, 0), (2352, 24), (2352, 16)):
                if _read(f, layout, 16, 6)[1:6] != b"CD001":
                    continue
                files = _files(f, layout)
                cnf = _read(f, layout, *files["SYSTEM.CNF"]).decode("ascii", "replace")
                elf = re.search(r"BOOT2\s*=\s*cdrom0:\\?([^;\s]+)", cnf, re.I).group(1).upper()
                data = _read(f, layout, *files[elf])
                crc = 0
                for word in array.array("I", data[:len(data) // 4 * 4]):
                    crc ^= word
                return f"{elf.replace('_', '-').replace('.', '')}_{crc:08X}"
    except (OSError, KeyError, AttributeError, ValueError):
        pass
    return None


def describe(path):
    """Dados de um jogo, para o menu e para o configure_pcsx2.py."""
    game_id = identify(path)
    # A pasta também conta: há imagens que só têm o serial no nome.
    names = f"{path.parent.name} {path.stem}".lower()
    junior = "junior" in names or bool(game_id) and game_id.split("_")[0] in JUNIOR_SERIALS
    title = path.stem
    if "buzz" not in title.lower() and "buzz" in path.parent.name.lower():
        title = path.parent.name
    return {
        "path": str(path),
        "title": title,
        "id": game_id,
        "junior": junior,
        "buzz": junior or "buzz" in names,
    }


def find_games(folder):
    """Todos os jogos da pasta, com os Buzz! primeiro."""
    if not folder.is_dir():
        return []
    games = [
        describe(path)
        for path in folder.rglob("*")
        if path.suffix.lower() in EXTENSIONS and path.is_file() and path.stat().st_size >= MIN_SIZE
    ]
    return sorted(games, key=lambda g: (not g["buzz"], g["title"].lower()))


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else settings.load()["PS2_GAMES_DIR"]
    # JSON só com ASCII: o PowerShell 5.1 lê a saída na página de código da consola.
    print(json.dumps([describe(target)] if target.is_file() else find_games(target)))
