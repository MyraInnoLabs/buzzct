# buzzct

Transforma até 8 telemóveis em buzzers para jogar Buzz! no PCSX2.

Cada telemóvel abre uma página na rede local. O `server.py`, a correr no PC, cria um comando virtual por jogador com o ViGEm Bus Driver, e o PCSX2 lê esses comandos através de dois *Buzz Controllers*, um em cada porta USB. Opcionalmente, o Sunshine/Moonlight envia a imagem para a TV.

```
telemóvel ──Wi-Fi──► server.py ──ViGEm──► comandos virtuais ──► PCSX2 ──(Sunshine/Moonlight)──► TV
```

## O que precisas

- Um PC com Windows 10 ou 11 de 64 bits.
- **A BIOS de uma PS2** (um ficheiro `.bin`) e **os teus jogos Buzz!** (de preferência em `.iso`). Têm direitos de autor, por isso não vêm com o projeto. O PCSX2 explica como os tirar da [tua consola](https://pcsx2.net/docs/setup/bios) e dos [teus discos](https://pcsx2.net/docs/setup/discs).
- Telemóveis com o **Firefox**, na mesma rede Wi-Fi do PC. O Chrome no Android dá `ERR_TOO_MANY_RETRIES` com esta página.

O resto (Python, [PCSX2](https://pcsx2.net/), [ViGEm Bus Driver](https://github.com/nefarius/ViGEmBus/releases) e Visual C++) é instalado pelo `instalar.cmd`, se faltar.

## Instalar (uma vez)

1. Põe o projeto numa pasta com um caminho curto, como `C:\buzzct`. Se for um ZIP, extrai-o primeiro.
2. Copia a BIOS para a pasta `bios` e os jogos para a pasta `jogos`. O nome do ficheiro ou da pasta do jogo tem de ter "Buzz", e "Junior" nos Buzz! Junior.
3. Faz duplo clique no **`instalar.cmd`** e aceita os pedidos do Windows. Se aparecer "O Windows protegeu o seu PC", escolhe **Mais informações > Executar mesmo assim**.

No fim aparece "Tudo pronto". Se algo falhar, a mensagem diz o que fazer; corre o `instalar.cmd` outra vez e ele continua onde ficou.

O instalador:
- Instala os programas que faltam, a partir das páginas oficiais, e confirma cada ficheiro antes de o instalar.
- Configura o PCSX2: BIOS, pasta dos jogos e *Buzz Controllers*. Guarda antes uma cópia do `PCSX2.ini`.
- Abre a porta 8765 na firewall, só para a rede local e só em redes privadas. Se a tua rede estiver como pública, pergunta se a queres passar a privada.

## Jogar

1. Faz duplo clique no **`jogar.cmd`** e escolhe o jogo.
2. Em cada telemóvel, lê o código QR e abre a página no Firefox. Escolhe um jogador.
3. Quando todos tiverem entrado, carrega em Enter na janela do menu. O jogo abre em ecrã inteiro.

Quando fechas o jogo, fecha também o servidor. Os Buzz! normais aceitam até 8 jogadores e os Buzz! Junior até 4.

Para juntar mais jogos, copia-os para a pasta `jogos`: aparecem no menu.

## Usar outras pastas

Os caminhos estão no `.env`, que o instalador cria e que não vai para o Git. Se já tiveres a BIOS ou os jogos noutro sítio, muda o `BIOS_DIR` ou o `PS2_GAMES_DIR` e corre o `instalar.cmd` outra vez.

## Correr cada parte à mão

```powershell
.venv\Scripts\python configure_pcsx2.py   # configura o PCSX2 (tem de estar fechado)
.venv\Scripts\python server.py            # comandos virtuais e página dos telemóveis
```

O `server.py` tem de arrancar **antes** do PCSX2, para os comandos ficarem numerados pela ordem dos jogadores. Nos Buzz! Junior, usa `--players 4`. Com `--dry-run`, mostra os toques sem criar comandos virtuais.

## Pelo Sunshine/Moonlight

Opcional, para jogar na TV. Faz primeiro a instalação acima. O `sunshine_buzz.ps1` arranca o `server.py`, mostra o código QR na TV durante 20 segundos (Enter abre o jogo logo) e abre o PCSX2 em ecrã inteiro. Quando o jogo fecha, fecha também o servidor.

Cria uma aplicação no Sunshine por jogo:

| Campo | Valor |
|-------|-------|
| Command | `powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<pasta do projeto>\sunshine_buzz.ps1" -Game "<jogo>.iso"` |
| Undo Command | `powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<pasta do projeto>\sunshine_buzz.ps1" -Stop` |
| Continue streaming if the application exits quickly | desligado |

O `-Game` aceita um caminho completo, ou relativo à pasta dos jogos. O número de jogadores é escolhido pelo jogo. Para ter mais tempo com o QR no ecrã, junta `-QrSeconds 30`.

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
  - Usa o Firefox.
  - Corre o `instalar.cmd` outra vez: confirma a porta na firewall e se a rede está como privada.
  - Na firewall do Windows, em **Regras de Entrada**, apaga as regras do Python que estejam a bloquear. Aparecem se alguma vez recusaste o acesso, e ganham à porta aberta.
  - Confirma que o telemóvel está na mesma rede e não na rede de convidados.
  - Desliga qualquer VPN no PC ou no telemóvel.
- **Jogadores trocados.**
  - Confirma que não tens comandos ligados ao PC nem ao Moonlight.
  - Confirma que o `server.py` arrancou antes do PCSX2.
- **Um Buzz! Junior só responde ao jogador 5.**
  - Faltam as definições próprias do jogo. Confirma que o nome tem "Junior" e abre-o pelo `jogar.cmd`.
  - Se for uma imagem comprimida (`.chd`, `.cso`), usa a versão `.iso`. Ou junta o serial e o CRC, que aparecem no registo do PCSX2, à lista `JUNIOR_GAMES` do `games.py`, e corre o `configure_pcsx2.py`.
- **O jogo não aparece no menu.**
  - O nome do ficheiro ou da pasta tem de ter "Buzz".
- **Um botão do PCSX2 ficou com a tecla errada.**
  - Clica nele com o botão direito para o limpar.
  - Ou corre outra vez o `configure_pcsx2.py`.
- **WinError 206 ao arrancar.**
  - O caminho da pasta é demasiado comprido. Move o projeto para um caminho curto, como `C:\buzzct`.
- **Os botões ficam presos.**
  - Fecha a página no telemóvel. O servidor larga os botões quando a ligação cai, em até 5 segundos.
