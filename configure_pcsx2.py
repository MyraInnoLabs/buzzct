"""Configura os Buzz Controllers do PCSX2 para os comandos virtuais do server.py.

USB Port 1: jogadores 1-4 (SDL-0 a SDL-3). USB Port 2: jogadores 5-8 (SDL-4 a SDL-7),
necessária para o modo de 5 a 8 jogadores. Escreve no PCSX2.ini (com o PCSX2
fechado) e guarda uma cópia antes.
Os Buzz! Junior só leem os buzzers da USB Port 2, por isso ficam com definições
próprias (gamesettings): só a USB Port 2, com os jogadores 1-4.
Uso: python configure_pcsx2.py [--players 4|8] [caminho\\para\\PCSX2.ini]
"""

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

# Botão do buzzer -> botão SDL (A/Cruz, X/Quadrado, Y/Triângulo, B/Círculo, RB/R1).
SDL_BUTTONS = {
    "Red": "FaceSouth",
    "Blue": "FaceWest",
    "Orange": "FaceNorth",
    "Green": "FaceEast",
    "Yellow": "RightShoulder",
}
# Ficheiros de definições por jogo do PCSX2: <serial>_<CRC>.ini.
JUNIOR_GAMES = {
    "SCUS-97596_ACBAE08C": "Buzz! Junior Jungle Party",
    "SCUS-97597_60E1F7BB": "Buzz! Junior RoboJam",
    "SCES-55210_BE06F4E1": "Buzz! Junior Ace Racers",
    "SCES-54625_12C7B27E": "Buzz! Junior Monster Rumble",
    "SCES-54749_869259A9": "Buzz! Junior Dino Den",
}


def default_ini():
    for docs in (Path.home() / "Documents", Path.home() / "OneDrive" / "Documents"):
        ini = docs / "PCSX2" / "inis" / "PCSX2.ini"
        if ini.exists():
            return ini
    return None


def pcsx2_running():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq pcsx2-qt.exe"], capture_output=True, text=True).stdout
    return "pcsx2-qt.exe" in out.lower()


def buzz_section(first_sdl):
    """Um conjunto de 4 buzzers; os jogadores do conjunto são sempre 1-4 para o PCSX2."""
    lines = ["Type = BuzzDevice"]
    for player in range(1, 5):
        for colour, button in SDL_BUTTONS.items():
            lines.append(f"BuzzDevice_{colour}{player} = SDL-{first_sdl + player - 1}/{button}")
    return lines


def replace_section(lines, name, body):
    header = f"[{name}]"
    try:
        start = next(i for i, line in enumerate(lines) if line.strip() == header)
    except StopIteration:
        lines += ["", header] + body + [""]
        return
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("[")), len(lines))
    # Mantém a linha em branco que separa as secções.
    while end > start + 1 and not lines[end - 1].strip():
        end -= 1
    lines[start + 1:end] = body


def get_section(lines, name):
    header = f"[{name}]"
    try:
        start = next(i for i, line in enumerate(lines) if line.strip() == header)
    except StopIteration:
        return []
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("[")), len(lines))
    return [line for line in lines[start + 1:end] if line.strip()]


def write_junior_settings(ini, lines):
    """Comandos próprios para os Buzz! Junior: só a USB Port 2, com os jogadores 1-4.

    Com UseGameSettingsForController o PCSX2 ignora todos os comandos globais
    neste jogo, por isso copiam-se também as fontes de entrada e as teclas de atalho.
    """
    body = ["[Pad]", "UseGameSettingsForController = true", ""]
    for name in ("InputSources", "Hotkeys"):
        body += [f"[{name}]"] + get_section(lines, name) + [""]
    body += ["[USB1]", "Type = None", "", "[USB2]"] + buzz_section(0)
    folder = ini.parent.parent / "gamesettings"
    folder.mkdir(exist_ok=True)
    for file, title in JUNIOR_GAMES.items():
        (folder / f"{file}.ini").write_text("\n".join(body) + "\n", encoding="utf-8")
        print(f"{title}: só a USB Port 2, jogadores 1-4 ({folder / file}.ini)")


def main():
    parser = argparse.ArgumentParser(description="Configura os Buzz Controllers do PCSX2.")
    parser.add_argument("--players", type=int, choices=(4, 8), default=8)
    parser.add_argument("ini", nargs="?", type=Path)
    args = parser.parse_args()

    ini = args.ini or default_ini()
    if not ini or not ini.exists():
        sys.exit("Não encontrei o PCSX2.ini. Abre o PCSX2 uma vez, ou indica o caminho do ficheiro.")
    if pcsx2_running():
        sys.exit("Fecha o PCSX2 primeiro: ao sair, ele grava as definições por cima desta alteração.")

    lines = ini.read_text(encoding="utf-8-sig").splitlines()
    replace_section(lines, "USB1", buzz_section(0))
    if args.players == 8:
        replace_section(lines, "USB2", buzz_section(4))

    backup = ini.with_name(f"PCSX2.ini.{time.strftime('%Y%m%d-%H%M%S')}.bak")
    shutil.copy2(ini, backup)
    ini.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ports = "USB Port 1 e 2" if args.players == 8 else "USB Port 1"
    print(f"Buzz Controller configurado na {ports} em {ini}")
    print(f"Cópia do ficheiro anterior: {backup}")
    write_junior_settings(ini, lines)


if __name__ == "__main__":
    main()
