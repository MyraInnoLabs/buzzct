"""Prepara o PCSX2 para jogar Buzz! com os comandos virtuais do server.py.

- Buzz Controllers: USB Port 1 com os jogadores 1-4 (SDL-0 a SDL-3) e USB Port 2
  com os jogadores 5-8 (SDL-4 a SDL-7).
- BIOS: se o PCSX2 ainda não tiver uma válida, usa a da pasta BIOS_DIR.
- Jogos: junta a pasta PS2_GAMES_DIR à lista de jogos.
- Os Buzz! Junior só leem os buzzers da USB Port 2, por isso ficam com definições
  próprias (gamesettings): só a USB Port 2, com os jogadores 1-4.

Escreve no PCSX2.ini (com o PCSX2 fechado) e guarda uma cópia antes. Numa
instalação nova, cria primeiro as definições de origem do PCSX2.
Uso: python configure_pcsx2.py [--players 4|8] [caminho\\para\\PCSX2.ini]
     python configure_pcsx2.py --junior-game <imagem>   (só as definições desse jogo)
"""

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

import games
import settings

# Botão do buzzer -> botão SDL (A/Cruz, X/Quadrado, Y/Triângulo, B/Círculo, RB/R1).
SDL_BUTTONS = {
    "Red": "FaceSouth",
    "Blue": "FaceWest",
    "Orange": "FaceNorth",
    "Green": "FaceEast",
    "Yellow": "RightShoulder",
}


def pcsx2_running():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq pcsx2-qt.exe"], capture_output=True, text=True).stdout
    return "pcsx2-qt.exe" in (out or "").lower()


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


def get_values(lines, section, key):
    pairs = (line.partition("=") for line in get_section(lines, section))
    return [value.strip() for name, _, value in pairs if name.strip() == key]


def set_value(lines, section, key, value):
    body = [line for line in get_section(lines, section) if line.partition("=")[0].strip() != key]
    replace_section(lines, section, body + [f"{key} = {value}"])


def is_bios(path):
    """Uma BIOS de PS2 tem a tabela ROMDIR, com RESET e ROMVER, perto do início."""
    if not path.is_file() or not 1 << 20 <= path.stat().st_size <= 64 << 20:
        return False
    with open(path, "rb") as f:
        head = f.read(1 << 20)
    return b"RESET\0" in head and b"ROMVER\0" in head


def find_bios(folder):
    return sorted(p for p in folder.glob("*") if is_bios(p)) if folder.is_dir() else []


def current_bios(lines, data_dir):
    """Nome da BIOS que o PCSX2 já usa, ou None se não tiver uma válida."""
    folder = (get_values(lines, "Folders", "Bios") or ["bios"])[0]
    name = (get_values(lines, "Filenames", "BIOS") or [""])[0]
    return name if name and is_bios(data_dir / folder / name) else None


def configure_bios(lines, data_dir, bios_dir):
    """Mantém a BIOS que o PCSX2 já usa; sem uma válida, escolhe a da pasta BIOS_DIR."""
    name = current_bios(lines, data_dir)
    if name:
        print(f"BIOS: o PCSX2 já usa {name}")
        return
    found = find_bios(bios_dir)
    if not found:
        sys.exit(f"Não encontrei nenhuma BIOS de PS2 em {bios_dir}. Copia para lá a tua e corre isto outra vez.")
    set_value(lines, "Folders", "Bios", bios_dir)
    set_value(lines, "Filenames", "BIOS", found[0].name)
    print(f"BIOS: {found[0]}")
    if len(found) > 1:
        print("  Há mais do que uma; para trocar, usa Settings > BIOS no PCSX2.")


def write_junior_settings(data_dir, lines, game_ids):
    """Comandos próprios para os Buzz! Junior: só a USB Port 2, com os jogadores 1-4.

    Com UseGameSettingsForController o PCSX2 ignora todos os comandos globais
    neste jogo, por isso copiam-se também as fontes de entrada e as teclas de atalho.
    """
    body = ["[Pad]", "UseGameSettingsForController = true", ""]
    for name in ("InputSources", "Hotkeys"):
        body += [f"[{name}]"] + get_section(lines, name) + [""]
    body += ["[USB1]", "Type = None", "", "[USB2]"] + buzz_section(0)
    folder = data_dir / "gamesettings"
    folder.mkdir(exist_ok=True)
    for game_id, title in game_ids.items():
        (folder / f"{game_id}.ini").write_text("\n".join(body) + "\n", encoding="utf-8")
        print(f"{title}: só a USB Port 2, jogadores 1-4 ({folder / game_id}.ini)")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Prepara o PCSX2 para o Buzz!.")
    parser.add_argument("--players", type=int, choices=(4, 8), default=8)
    parser.add_argument("--junior-game", type=Path, help="cria só as definições deste Buzz! Junior, se faltarem")
    parser.add_argument("--check-bios", action="store_true", help="só confirma se há uma BIOS (código 0 ou 1)")
    parser.add_argument("ini", nargs="?", type=Path)
    args = parser.parse_args()

    config = settings.load()
    ini = args.ini or settings.pcsx2_data_dir(config["PCSX2_EXE"]) / "inis" / "PCSX2.ini"
    data_dir = ini.parent.parent

    if args.check_bios:
        lines = ini.read_text(encoding="utf-8-sig").splitlines() if ini.exists() else []
        sys.exit(0 if current_bios(lines, data_dir) or find_bios(config["BIOS_DIR"]) else 1)

    if args.junior_game:
        game = games.describe(args.junior_game)
        if game["id"] and ini.exists() and not (data_dir / "gamesettings" / f"{game['id']}.ini").exists():
            lines = ini.read_text(encoding="utf-8-sig").splitlines()
            write_junior_settings(data_dir, lines, {game["id"]: game["title"]})
        return

    if pcsx2_running():
        sys.exit("Fecha o PCSX2 primeiro: ao sair, ele grava as definições por cima desta alteração.")
    if not ini.exists() and not args.ini and config["PCSX2_EXE"].exists():
        print("Primeira utilização do PCSX2: a criar as definições de origem...")
        subprocess.run([str(config["PCSX2_EXE"]), "-testconfig"], timeout=60)
    if not ini.exists():
        sys.exit(f"Não encontrei o {ini}. Confirma o PCSX2_EXE no .env, ou indica o caminho do PCSX2.ini.")

    lines = ini.read_text(encoding="utf-8-sig").splitlines()
    configure_bios(lines, data_dir, config["BIOS_DIR"])
    # Com a BIOS escolhida, o assistente inicial já não faz falta e taparia o jogo.
    set_value(lines, "UI", "SetupWizardIncomplete", "false")
    set_value(lines, "InputSources", "SDL", "true")
    games_dir = config["PS2_GAMES_DIR"]
    known = {Path(value) for value in get_values(lines, "GameList", "RecursivePaths")}
    if games_dir.is_dir() and games_dir not in known:
        replace_section(lines, "GameList", get_section(lines, "GameList") + [f"RecursivePaths = {games_dir}"])
    replace_section(lines, "USB1", buzz_section(0))
    if args.players == 8:
        replace_section(lines, "USB2", buzz_section(4))

    backup = ini.with_name(f"PCSX2.ini.{time.strftime('%Y%m%d-%H%M%S')}.bak")
    shutil.copy2(ini, backup)
    ini.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ports = "USB Port 1 e 2" if args.players == 8 else "USB Port 1"
    print(f"Buzz Controller configurado na {ports} em {ini}")
    print(f"Cópia do ficheiro anterior: {backup}")

    juniors = dict(games.JUNIOR_GAMES)
    for game in games.find_games(games_dir):
        if game["junior"] and game["id"]:
            juniors.setdefault(game["id"], game["title"])
        elif game["junior"]:
            print(f"Aviso: não consegui ler {game['path']}. Se só responder ao jogador 5, usa a versão .iso.")
    write_junior_settings(data_dir, lines, juniors)


if __name__ == "__main__":
    main()
