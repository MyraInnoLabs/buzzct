# buzzct

Transforma até 8 telemóveis em buzzers para jogar Buzz! no PCSX2.

Cada telemóvel abre uma página na rede local. O `server.py`, a correr no PC, cria um comando virtual por jogador com o ViGEm Bus Driver, e o PCSX2 lê esses comandos através de dois *Buzz Controllers*, um em cada porta USB. Opcionalmente, o Sunshine/Moonlight envia a imagem para a TV.

```
telemóvel ──Wi-Fi──► server.py ──ViGEm──► comandos virtuais ──► PCSX2 ──(Sunshine/Moonlight)──► TV
```

## Requisitos

- Windows, com o [ViGEm Bus Driver](https://github.com/nefarius/ViGEmBus/releases).
- Python 3.10 ou mais recente.
- [PCSX2](https://pcsx2.net/) 2.x.
- O PC e os telemóveis na mesma rede Wi-Fi, definida como **rede privada** no Windows.
- **Firefox** nos telemóveis (o Chrome no Android dá `ERR_TOO_MANY_RETRIES` com esta página).

## Instalação

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env
```

Ajusta os caminhos no `.env`. Ele não vai para o Git.

Se o Python só tiver autorização da firewall para redes públicas, os telemóveis não chegam à página. Abre só a porta 8765, só na rede local (PowerShell como administrador):

```powershell
New-NetFirewallRule -DisplayName "Buzz (porta 8765)" -Direction Inbound -Protocol TCP -LocalPort 8765 -RemoteAddress LocalSubnet -Action Allow -Profile Private
```

## Configurar o PCSX2 (uma vez)

Com o PCSX2 fechado:

```powershell
.venv\Scripts\python configure_pcsx2.py
```

Este comando faz três coisas:
- Guarda uma cópia do `PCSX2.ini`.
- Põe um Buzz Controller na **USB Port 1** (jogadores 1-4) e outro na **USB Port 2** (jogadores 5-8).
- Cria definições próprias para os **Buzz! Junior**. Esses jogos só leem a USB Port 2, por isso ficam com os jogadores 1-4 nessa porta.

## Jogar

1. Corre `.venv\Scripts\python server.py`. Aparecem um endereço e um código QR.
2. Abre o endereço no telemóvel, escolhe um jogador e carrega nos botões. Cada toque aparece no terminal.
3. Abre o PCSX2 e arranca o jogo. O `server.py` tem de arrancar **antes** do PCSX2, para os comandos ficarem numerados pela ordem dos jogadores.

Para experimentar sem criar comandos virtuais, usa `server.py --dry-run`. Nos Buzz! Junior, usa `--players 4`.

## Pelo Sunshine/Moonlight

O `sunshine_buzz.ps1` faz o passo 1 e o passo 3 sozinho. Arranca o `server.py`, mostra o código QR na TV durante 20 segundos (Enter abre o jogo logo) e abre o PCSX2 em ecrã inteiro. Quando o jogo fecha, fecha também o servidor.

Cria uma aplicação no Sunshine por jogo:

| Campo | Valor |
|-------|-------|
| Command | `powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<pasta do projeto>\sunshine_buzz.ps1" -Game "<jogo>.iso"` |
| Undo Command | `powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<pasta do projeto>\sunshine_buzz.ps1" -Stop` |
| Continue streaming if the application exits quickly | desligado |

O `-Game` aceita um caminho completo, ou relativo ao `PS2_GAMES_DIR` do `.env`. Nos Buzz! Junior, junta `-Players 4`. Para ter mais tempo com o QR no ecrã, junta `-QrSeconds 30`.

Não ligues nenhum comando ao cliente do Moonlight durante o Buzz!. O Sunshine criaria mais um comando Xbox virtual, e os números dos jogadores ficavam trocados. Teclado e rato podem estar ligados.

## Como os jogadores chegam ao PCSX2

O Windows só aceita 4 comandos Xbox, por isso os jogadores 5 a 8 são comandos DualShock 4. Com esta mistura, o PCSX2 numera-os sempre pela ordem dos jogadores.

| Jogador | Comando virtual | No PCSX2 | Porta USB |
|---------|-----------------|----------|-----------|
| 1-4     | Xbox 360        | SDL-0 a SDL-3 | USB Port 1 (Buzz! Junior: USB Port 2) |
| 5-8     | DualShock 4     | SDL-4 a SDL-7 | USB Port 2 |

| Buzzer   | Xbox 360 | DualShock 4 | SDL           |
|----------|----------|-------------|---------------|
| Vermelho | A        | Cruz        | FaceSouth     |
| Azul     | X        | Quadrado    | FaceWest      |
| Laranja  | Y        | Triângulo   | FaceNorth     |
| Verde    | B        | Círculo     | FaceEast      |
| Amarelo  | RB       | R1          | RightShoulder |

## Problemas conhecidos

- **O telemóvel não abre a página.**
  - Confirma a regra da firewall, mais acima.
  - Confirma que o telemóvel está na mesma rede e não na rede de convidados.
  - Desliga qualquer VPN no PC ou no telemóvel.
- **Jogadores trocados.**
  - Confirma que não tens comandos ligados ao Moonlight.
  - Confirma que o `server.py` arrancou antes do PCSX2.
- **Um Buzz! Junior só responde ao jogador 5.**
  - Faltam as definições próprias do jogo. Corre outra vez o `configure_pcsx2.py`.
  - Se o jogo não estiver na lista `JUNIOR_GAMES`, junta-lhe o serial e o CRC. Aparecem no registo do PCSX2.
- **Um botão do PCSX2 ficou com a tecla errada.**
  - Clica nele com o botão direito para o limpar.
  - Ou corre outra vez o `configure_pcsx2.py`.
- **WinError 206 ao arrancar.**
  - O caminho da pasta é demasiado comprido. Move o projeto para um caminho curto, como `C:\buzzct`.
- **Os botões ficam presos.**
  - Fecha a página no telemóvel. O servidor larga os botões quando a ligação cai, em até 5 segundos.
