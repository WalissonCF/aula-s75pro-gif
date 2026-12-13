# AULA S75 Pro — GIF na telinha pelo Mac / GIF uploader for macOS

**[🇧🇷 Português](#-português)** · **[🇺🇸 English](#-english)**

> ⚠️ **Só macOS / macOS only.** Projeto não oficial, sem ligação com a AULA. / Unofficial project, not affiliated with AULA.

---

## 🇧🇷 Português

O driver oficial da AULA para o teclado **S75 Pro** só existe para Windows. Este projeto permite trocar o GIF da telinha **direto do macOS**, sem Windows, sem máquina virtual e sem navegador.

Ele aceita:

- **GIF animado**
- **Imagem parada** (PNG, JPG…)
- **Vídeo** (MP4, MOV, MKV, WEBM…): você escolhe o trecho e ele vira animação

### ✅ Requisitos

| O quê | Observação |
|---|---|
| Mac com **macOS** | Apple Silicon (M1/M2/M3/M4…) ou Intel |
| [Homebrew](https://brew.sh) | O instalador usa para baixar `hidapi` e `ffmpeg` |
| Python 3 | Já vem com as ferramentas de linha de comando da Apple. Se faltar, rode `xcode-select --install` |
| **Cabo USB-C** | ⚠️ A tela **só** pode ser alterada pelo cabo. Bluetooth e o receptor 2.4G não funcionam para isso |

### 📦 Instalação (uma vez só)

Abra o **Terminal** e rode:

```bash
git clone https://github.com/WalissonCF/aula-s75pro-gif.git
cd aula-s75pro-gif
./instalar.command
```

O instalador:
1. instala `hidapi` (para conversar com o teclado via USB) e `ffmpeg` (para ler vídeos) pelo Homebrew;
2. cria um ambiente Python isolado (`.venv`) com o Pillow (para tratar as imagens).

### 🚀 Como usar

1. **Ligue o S75 Pro no Mac com o cabo USB-C.** Se puder, ligue direto no Mac, sem hub.
2. Dê **dois cliques** em **`Enviar GIF para o S75 Pro.command`**.
3. Escolha o GIF, a imagem ou o vídeo.
   - Se for **vídeo**, ele pergunta de onde começar (ex.: `1:23`) e quantos segundos pegar.
4. Espere a barra de progresso chegar em 100%. Pronto!
5. Pode tirar o cabo: **o GIF fica salvo no teclado** e continua lá no Bluetooth/2.4G.

> **Primeira vez:** se o macOS disser que não pode abrir o arquivo `.command`, clique nele com o **botão direito → Abrir → Abrir**. Isso só é preciso uma vez.

#### Pelo Terminal (opções avançadas)

```bash
# GIF ou imagem
./.venv/bin/python enviar_gif.py meu.gif

# Vídeo: 4 segundos a partir de 1min23s
./.venv/bin/python enviar_gif.py episodio.mp4 --inicio 1:23 --duracao 4

# Só gerar a prévia (meu-previa-s75.gif) para ver como vai ficar, sem enviar
./.venv/bin/python enviar_gif.py meu.gif --so-previa

# Ver se o Mac está enxergando o teclado
./.venv/bin/python enviar_gif.py --listar
```

| Opção | O que faz | Padrão |
|---|---|---|
| `--max-quadros N` | Limite de quadros (1–255). Mais quadros = envio mais demorado | `60` |
| `--ajuste cover` | Corta a imagem para **preencher** a tela | ✅ |
| `--ajuste contain` | Mostra a imagem **inteira**, com faixas pretas | |
| `--girar 90/180/270` | Gira a imagem antes (bom para GIF deitado) | `0` |
| `--inicio` | Vídeo: de onde começar (`83`, `1:23` ou `0:01:23`) | `0` |
| `--duracao` | Vídeo: quantos segundos pegar | `4` |
| `--fps` | Vídeo: quadros por segundo | até 15 |
| `--so-previa` | Só gera a prévia, não envia | |

### 💡 Dicas

- A tela tem **135 × 240 pixels, em pé** (mais alta que larga). GIFs **verticais**, como wallpapers animados de celular, ficam muito melhores. GIFs largos têm as laterais cortadas.
- O envio é lento por causa do USB do teclado: **cerca de 0,11 s por bloco de 4 KB**.
  - imagem parada: ~2 s
  - GIF de 30 quadros: ~50 s
  - GIF de 60 quadros: ~1min45
- Se o GIF tiver mais quadros que o limite, o programa **pula quadros de forma uniforme** e soma os tempos. Assim a animação continua na velocidade original, só com menos fluidez.
- A tela guarda **um GIF por vez**. Cada envio substitui o anterior.
- Para escolher a página da tela (GIF, relógio etc.), use o **knob**. **Fn + knob** (segurando) alterna o knob entre tela e volume.

### 🛠️ Problemas comuns

| Problema | Solução |
|---|---|
| "Teclado não encontrado pelo cabo" | Confira se está no **cabo USB-C** e no modo com fio. Tente outra porta, sem hub. Rode `--listar` |
| "O teclado recusou o comando" | Desconecte e reconecte o cabo e envie de novo |
| A tela ficou estranha / pela metade | Envie qualquer GIF de novo. Um envio bom corrige |
| "hidapi não encontrado" | Rode `./instalar.command` de novo |
| O macOS bloqueia o `.command` | Botão direito → **Abrir** |

### 🔍 Como funciona

O S75 Pro usa um controlador **SONiX** (USB `0c45:800a`), o mesmo do AULA EA75 Max. Pelo cabo, ele expõe duas interfaces HID de fabricante:

| Interface | Usage page | Uso |
|---|---|---|
| Controle | `0xFF13` | Comandos de 64 bytes (feature reports) |
| Dados | `0xFF68` | Blocos de 4096 bytes com os pixels |

A sequência de envio é:

```
04 18                         → inicia a sessão
04 72 01 .. <nº de blocos>    → avisa quantos blocos vêm
[bloco de 4096 bytes] × N     → cada bloco é confirmado pelo teclado
04 02                         → aplica (só depois de TODOS os blocos)
```

O conteúdo enviado tem este formato:

- um cabeçalho de **256 bytes**:
  - byte 0: número de quadros;
  - bytes 1…n: duração de cada quadro, em unidades de ~2 ms;
- os quadros em **RGB565 little-endian**, 135 × 240, linha por linha;
- zeros no final, até completar um múltiplo de 4096 bytes.

O byte 3 de cada resposta de controle é o status do firmware (`0xFF` = recusado), e o programa confere esse byte em todos os comandos.

Para chegar nisso, abri o instalador oficial (sem executar) e confirmei VID/PID e resolução da tela (135×240) no `config.xml` e no GIF de fábrica. O protocolo veio do projeto **[aula-ea75max](https://github.com/pedrovrima/aula-ea75max)** (MIT), que fez a engenharia reversa no EA75 Max. Obrigado!

### ⚖️ Aviso

Use por sua conta e risco. O projeto não tem nenhuma ligação com a AULA. Os GIFs, imagens e vídeos são seus. Este repositório não inclui nenhum conteúdo com direitos autorais.

Licença: [MIT](LICENSE).

---

## 🇺🇸 English

AULA's official driver for the **S75 Pro** keyboard is Windows-only. This project lets you change the little screen's GIF **straight from macOS**: no Windows, no virtual machine, no browser.

It accepts:

- **Animated GIFs**
- **Still images** (PNG, JPG…)
- **Videos** (MP4, MOV, MKV, WEBM…): pick a clip and it becomes an animation

### ✅ Requirements

| What | Notes |
|---|---|
| A Mac running **macOS** | Apple Silicon (M1/M2/M3/M4…) or Intel |
| [Homebrew](https://brew.sh) | The installer uses it to get `hidapi` and `ffmpeg` |
| Python 3 | Ships with Apple's command line tools. If missing, run `xcode-select --install` |
| **USB-C cable** | ⚠️ The screen can **only** be written over the cable. Bluetooth and the 2.4 GHz dongle won't work for this |

### 📦 Install (once)

Open **Terminal** and run:

```bash
git clone https://github.com/WalissonCF/aula-s75pro-gif.git
cd aula-s75pro-gif
./instalar.command
```

The installer:
1. installs `hidapi` (to talk to the keyboard over USB) and `ffmpeg` (to read videos) through Homebrew;
2. creates an isolated Python environment (`.venv`) with Pillow (for image processing).

### 🚀 Usage

1. **Plug the S75 Pro into your Mac with the USB-C cable.** Plug it straight into the Mac if you can, without a hub.
2. **Double-click** **`Enviar GIF para o S75 Pro.command`** ("Send GIF to the S75 Pro").
3. Pick a GIF, image or video.
   - For a **video**, it asks where to start (e.g. `1:23`) and how many seconds to take.
4. Wait for the progress bar to reach 100%. Done!
5. You can unplug it: **the GIF is stored on the keyboard** and stays there over Bluetooth/2.4 GHz.

> **First run:** if macOS refuses to open the `.command` file, **right-click it → Open → Open**. You only need to do this once.

#### From Terminal (advanced options)

```bash
# GIF or image
./.venv/bin/python enviar_gif.py my.gif

# Video: 4 seconds starting at 1m23s
./.venv/bin/python enviar_gif.py episode.mp4 --inicio 1:23 --duracao 4

# Only write a preview (my-previa-s75.gif) to see how it will look, without uploading
./.venv/bin/python enviar_gif.py my.gif --so-previa

# Check whether the Mac can see the keyboard
./.venv/bin/python enviar_gif.py --listar
```

| Option | What it does | Default |
|---|---|---|
| `--max-quadros N` | Frame limit (1–255). More frames = longer upload | `60` |
| `--ajuste cover` | Crops the image to **fill** the screen | ✅ |
| `--ajuste contain` | Shows the **whole** image, with black bars | |
| `--girar 90/180/270` | Rotates the image first (handy for landscape GIFs) | `0` |
| `--inicio` | Video: start time (`83`, `1:23` or `0:01:23`) | `0` |
| `--duracao` | Video: how many seconds to take | `4` |
| `--fps` | Video: frames per second | up to 15 |
| `--so-previa` | Only writes the preview, does not upload | |

### 💡 Tips

- The screen is **135 × 240 pixels, portrait** (taller than wide). **Vertical** GIFs, like animated phone wallpapers, look much better. Wide GIFs get their sides cropped.
- Uploading is slow because of the keyboard's USB link: **about 0.11 s per 4 KB chunk**.
  - still image: ~2 s
  - 30-frame GIF: ~50 s
  - 60-frame GIF: ~1m45s
- If a GIF has more frames than the limit, the tool **drops frames evenly** and adds up their durations. The animation keeps its original speed and just looks a bit less smooth.
- The screen holds **one GIF at a time**. Each upload replaces the previous one.
- To pick the screen page (GIF, clock, etc.), use the **knob**. **Fn + knob** (long press) switches the knob between screen and volume.

### 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| "Teclado não encontrado pelo cabo" (keyboard not found) | Make sure it's on the **USB-C cable** and in wired mode. Try another port, without a hub. Run `--listar` |
| "O teclado recusou o comando" (command rejected) | Unplug and replug the cable, then upload again |
| Screen looks broken / half drawn | Upload any GIF again. A good upload fixes it |
| "hidapi não encontrado" (hidapi not found) | Run `./instalar.command` again |
| macOS blocks the `.command` file | Right-click → **Open** |

### 🔍 How it works

The S75 Pro uses a **SONiX** controller (USB `0c45:800a`), the same one as the AULA EA75 Max. Over the cable it exposes two vendor HID interfaces:

| Interface | Usage page | Purpose |
|---|---|---|
| Control | `0xFF13` | 64-byte commands (feature reports) |
| Data | `0xFF68` | 4096-byte pixel chunks |

The upload sequence is:

```
04 18                       → begin session
04 72 01 .. <chunk count>   → announce how many chunks follow
[4096-byte chunk] × N       → each chunk is acknowledged by the keyboard
04 02                       → apply (only after ALL chunks)
```

The uploaded data has this layout:

- a **256-byte header**:
  - byte 0: frame count;
  - bytes 1…n: each frame's duration, in ~2 ms units;
- the frames in **RGB565 little-endian**, 135 × 240, row by row;
- zero padding up to a multiple of 4096 bytes.

Byte 3 of every control reply is the firmware's status (`0xFF` = rejected), and the tool checks it on every command.

To get here, I unpacked the official installer (without running it) and confirmed the VID/PID and the screen size (135×240) from its `config.xml` and stock GIF. The protocol comes from the **[aula-ea75max](https://github.com/pedrovrima/aula-ea75max)** project (MIT), which reverse-engineered the EA75 Max. Thank you!

### ⚖️ Disclaimer

Use at your own risk. This project has no connection to AULA. GIFs, images and videos are your own. This repository contains no copyrighted media.

License: [MIT](LICENSE).
