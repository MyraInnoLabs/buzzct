"""Servidor Buzz: cada telemóvel na rede local passa a ser o buzzer de um jogador.

Cria até 8 comandos virtuais (ViGEm) que o PCSX2 vê como comandos normais:
jogadores 1-4 em Xbox 360 e jogadores 5-8 em DualShock 4, porque o Windows
só aceita 4 comandos Xbox. Assim o PCSX2 numera-os SDL-0 a SDL-7 pela ordem
dos jogadores.
Com --dry-run não cria comandos: só mostra os toques no terminal.
"""

import argparse
import json
import socket
import sys
import time
from pathlib import Path

from aiohttp import WSMsgType, web

XBOX_PLAYERS = 4
BUTTONS = ("red", "blue", "orange", "green", "yellow")
BUTTON_NAMES = {
    "red": "VERMELHO",
    "blue": "azul",
    "orange": "laranja",
    "green": "verde",
    "yellow": "amarelo",
}
INDEX_HTML = Path(__file__).resolve().parent / "static" / "index.html"


def log(text):
    stamp = time.strftime("%H:%M:%S") + f".{int(time.time() * 1000) % 1000:03d}"
    print(f"{stamp}  {text}", flush=True)


class NullPad:
    """Comando falso para --dry-run."""

    def set(self, button, pressed):
        pass

    def release_all(self):
        pass


class VirtualPad:
    """Comando virtual ViGEm (Xbox 360 ou DualShock 4)."""

    def __init__(self, kind):
        import vgamepad as vg

        if kind == "ds4":
            b = vg.DS4_BUTTONS
            self._pad = vg.VDS4Gamepad()
            self._map = {
                "red": b.DS4_BUTTON_CROSS,
                "blue": b.DS4_BUTTON_SQUARE,
                "orange": b.DS4_BUTTON_TRIANGLE,
                "green": b.DS4_BUTTON_CIRCLE,
                "yellow": b.DS4_BUTTON_SHOULDER_RIGHT,
            }
        else:
            b = vg.XUSB_BUTTON
            self._pad = vg.VX360Gamepad()
            self._map = {
                "red": b.XUSB_GAMEPAD_A,
                "blue": b.XUSB_GAMEPAD_X,
                "orange": b.XUSB_GAMEPAD_Y,
                "green": b.XUSB_GAMEPAD_B,
                "yellow": b.XUSB_GAMEPAD_RIGHT_SHOULDER,
            }
        self.release_all()

    def set(self, button, pressed):
        if pressed:
            self._pad.press_button(button=self._map[button])
        else:
            self._pad.release_button(button=self._map[button])
        self._pad.update()

    def release_all(self):
        self._pad.reset()
        self._pad.update()


class Hub:
    """Quem está ligado, que jogador controla e que botões estão premidos."""

    def __init__(self, pads):
        self.pads = pads
        self.owners = {}  # jogador -> (websocket, id do telemóvel)
        self.held = {p: set() for p in range(1, len(pads) + 1)}
        self.clients = set()

    def slots_msg(self):
        return {"t": "slots", "count": len(self.pads), "taken": sorted(self.owners)}

    async def broadcast_slots(self):
        msg = self.slots_msg()
        for ws in list(self.clients):
            try:
                await ws.send_json(msg)
            except (ConnectionResetError, RuntimeError):
                pass

    def set_button(self, player, button, pressed):
        held = self.held[player]
        if pressed == (button in held):
            return
        if pressed:
            held.add(button)
        else:
            held.discard(button)
        self.pads[player - 1].set(button, pressed)
        log(f"J{player}  {BUTTON_NAMES[button]:<9} {'carregou' if pressed else 'largou'}")

    def release(self, player):
        if self.held[player]:
            self.held[player].clear()
            self.pads[player - 1].release_all()

    def leave(self, player):
        self.release(player)
        self.owners.pop(player, None)
        log(f"J{player}  saiu")


async def index(request):
    return web.FileResponse(INDEX_HTML, headers={"Cache-Control": "no-store"})


async def ws_handler(request):
    hub = request.app["hub"]
    ws = web.WebSocketResponse(heartbeat=5)
    await ws.prepare(request)
    hub.clients.add(ws)
    player = None
    await ws.send_json(hub.slots_msg())
    try:
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            try:
                data = json.loads(msg.data)
            except ValueError:
                continue
            kind = data.get("t")

            if kind == "btn":
                if player and data.get("b") in BUTTONS:
                    hub.set_button(player, data["b"], bool(data.get("d")))

            elif kind == "ping":
                await ws.send_json({"t": "pong", "id": data.get("id")})

            elif kind == "join":
                p, cid = data.get("p"), str(data.get("cid", ""))
                if type(p) is not int or not 1 <= p <= len(hub.pads):
                    continue
                if p == player:
                    await ws.send_json({"t": "joined", "p": p})
                    continue
                owner = hub.owners.get(p)
                if owner and not (cid and owner[1] == cid):
                    await ws.send_json({"t": "error", "msg": f"O jogador {p} já está ocupado."})
                    continue
                if player:
                    hub.leave(player)
                player = p
                hub.owners[p] = (ws, cid)
                if owner:
                    # O mesmo telemóvel voltou a ligar-se antes de a ligação antiga cair.
                    hub.release(p)
                    await owner[0].close()
                    log(f"J{p}  voltou a ligar-se ({request.remote})")
                else:
                    log(f"J{p}  entrou ({request.remote})")
                await ws.send_json({"t": "joined", "p": p})
                await hub.broadcast_slots()

            elif kind == "leave":
                if player:
                    hub.leave(player)
                    player = None
                await ws.send_json({"t": "left"})
                await hub.broadcast_slots()
    finally:
        hub.clients.discard(ws)
        owner = hub.owners.get(player)
        if owner and owner[0] is ws:
            hub.leave(player)
            await hub.broadcast_slots()
    return ws


def lan_addresses():
    """Endereço IPv4 da rede local (o da rota por omissão primeiro)."""
    found = []
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        found.append(s.getsockname()[0])
    except OSError:
        pass
    finally:
        s.close()
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if ip not in found and not ip.startswith(("127.", "169.254.")):
                found.append(ip)
    except OSError:
        pass
    return found or ["127.0.0.1"]


def print_qr(url):
    try:
        import qrcode
    except ImportError:
        return
    qr = qrcode.QRCode(border=1)
    qr.add_data(url)
    qr.make(fit=True)
    try:
        qr.print_ascii(invert=True)
    except UnicodeEncodeError:
        pass


def create_pads(count):
    pads = []
    for player in range(1, count + 1):
        kind = "x360" if player <= XBOX_PLAYERS else "ds4"
        pads.append(VirtualPad(kind))
        print(f"Comando virtual {kind} do jogador {player} criado")
        # Criados um a um para o Windows os numerar pela ordem dos jogadores.
        time.sleep(0.3)
    return pads


def main():
    parser = argparse.ArgumentParser(description="Telemóveis como buzzers para o PCSX2.")
    parser.add_argument("--dry-run", action="store_true", help="não cria comandos; só mostra os toques")
    parser.add_argument("--players", type=int, choices=(4, 8), default=8, help="número de jogadores")
    parser.add_argument("--host", default="0.0.0.0")
    # Porta só para isto, e não a 8000 comum, para a regra da firewall não abrir outros servidores.
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        # line_buffering: no Git Bash o stdout não é uma consola e ficaria retido.
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)

    if args.dry_run:
        print("Modo de simulação: não são criados comandos virtuais.")
        pads = [NullPad() for _ in range(args.players)]
    else:
        try:
            pads = create_pads(args.players)
        except Exception as exc:
            print(f"Não foi possível criar os comandos virtuais: {exc}")
            if getattr(exc, "winerror", None) == 206:
                print("O caminho da pasta é demasiado comprido. Move o buzz-web para, por exemplo, C:\\buzz-web.")
            else:
                print("Confirma que o ViGEm Bus Driver está instalado, ou corre com --dry-run.")
            sys.exit(1)

    app = web.Application()
    app["hub"] = Hub(pads)
    app.router.add_get("/", index)
    app.router.add_get("/ws", ws_handler)

    addresses = lan_addresses()
    url = f"http://{addresses[0]}:{args.port}"
    print()
    print(f"Abre no telemóvel (mesma rede Wi-Fi):  {url}")
    for other in addresses[1:]:
        print(f"  ou, se não funcionar:  http://{other}:{args.port}")
    print_qr(url)
    print("Ctrl+C para sair.\n")

    web.run_app(app, host=args.host, port=args.port, print=None)


if __name__ == "__main__":
    main()
