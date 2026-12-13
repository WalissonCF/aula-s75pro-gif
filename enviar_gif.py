#!/usr/bin/env python3
"""Envia um GIF ou imagem para a telinha do teclado AULA S75 Pro pelo Mac.

O driver oficial da AULA só roda no Windows. Este script fala direto com o
teclado via HID (USB), usando o protocolo que pedrovrima levantou para o
AULA EA75 Max, que tem o mesmo chip SONiX (0c45:800a) e a mesma tela de
135x240 em pé: https://github.com/pedrovrima/aula-ea75max (licença MIT).

Uso:
    python3 enviar_gif.py meu.gif
    python3 enviar_gif.py meu.gif --max-quadros 40 --ajuste contain
    python3 enviar_gif.py video.mp4 --inicio 1:23 --duracao 4
    python3 enviar_gif.py meu.gif --so-previa      # só gera a prévia, não envia
    python3 enviar_gif.py --listar                 # mostra as interfaces do teclado

O teclado PRECISA estar ligado no cabo USB-C (Bluetooth e 2.4G não servem).
"""

from __future__ import annotations

import argparse
import ctypes
import sys
import time
from pathlib import Path

# ---------------------------------------------------------------- hidapi --

VID, PID = 0x0C45, 0x800A
CONTROLE_PAGE = 0xFF13   # comandos de 64 bytes (feature reports)
DADOS_PAGE = 0xFF68      # blocos de 4096 bytes com os pixels

for _lib in ("/opt/homebrew/opt/hidapi/lib/libhidapi.dylib",
             "/usr/local/opt/hidapi/lib/libhidapi.dylib"):
    if Path(_lib).exists():
        h = ctypes.CDLL(_lib)
        break
else:
    sys.exit("hidapi não encontrado. Instale com:  brew install hidapi")


class _DevInfo(ctypes.Structure):
    pass


_DevInfo._fields_ = [
    ("path", ctypes.c_char_p),
    ("vendor_id", ctypes.c_ushort),
    ("product_id", ctypes.c_ushort),
    ("serial_number", ctypes.c_wchar_p),
    ("release_number", ctypes.c_ushort),
    ("manufacturer_string", ctypes.c_wchar_p),
    ("product_string", ctypes.c_wchar_p),
    ("usage_page", ctypes.c_ushort),
    ("usage", ctypes.c_ushort),
    ("interface_number", ctypes.c_int),
    ("next", ctypes.POINTER(_DevInfo)),
]
h.hid_init.restype = ctypes.c_int
h.hid_enumerate.restype = ctypes.POINTER(_DevInfo)
h.hid_enumerate.argtypes = [ctypes.c_ushort, ctypes.c_ushort]
h.hid_free_enumeration.argtypes = [ctypes.POINTER(_DevInfo)]
h.hid_open_path.restype = ctypes.c_void_p
h.hid_open_path.argtypes = [ctypes.c_char_p]
h.hid_close.argtypes = [ctypes.c_void_p]
h.hid_error.restype = ctypes.c_wchar_p
h.hid_error.argtypes = [ctypes.c_void_p]
for _fn in ("hid_send_feature_report", "hid_get_feature_report", "hid_write"):
    getattr(h, _fn).restype = ctypes.c_int
    getattr(h, _fn).argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
h.hid_read_timeout.restype = ctypes.c_int
h.hid_read_timeout.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_int]


def listar_interfaces() -> list[dict]:
    h.hid_init()
    saida, cab = [], h.hid_enumerate(VID, PID)
    cur = cab
    while cur:
        d = cur.contents
        saida.append({"path": d.path.decode(), "usage_page": d.usage_page,
                      "usage": d.usage, "iface": d.interface_number,
                      "produto": d.product_string})
        cur = d.next
    if cab:
        h.hid_free_enumeration(cab)
    return saida


class _Dev:
    def __init__(self, path: str):
        self.h = h.hid_open_path(path.encode())
        if not self.h:
            raise OSError("não consegui abrir o teclado: %s" % h.hid_error(None))

    def send_feature(self, data: bytes) -> None:
        buf = b"\x00" + data
        if h.hid_send_feature_report(self.h, buf, len(buf)) < 0:
            raise OSError("send_feature: %s" % h.hid_error(self.h))

    def get_feature(self, size: int = 64) -> bytes:
        buf = ctypes.create_string_buffer(size + 1)
        r = h.hid_get_feature_report(self.h, buf, size + 1)
        if r < 0:
            raise OSError("get_feature: %s" % h.hid_error(self.h))
        return bytes(buf.raw[1:r]) if r > 0 else b""

    def write(self, data: bytes) -> None:
        buf = b"\x00" + data
        if h.hid_write(self.h, buf, len(buf)) < 0:
            raise OSError("write: %s" % h.hid_error(self.h))

    def read(self, size: int = 64, timeout_ms: int = 200) -> bytes:
        buf = ctypes.create_string_buffer(size)
        r = h.hid_read_timeout(self.h, buf, size, timeout_ms)
        if r < 0:
            raise OSError("read: %s" % h.hid_error(self.h))
        return bytes(buf.raw[:r])

    def close(self) -> None:
        if self.h:
            h.hid_close(self.h)
            self.h = None


class ComandoRecusado(RuntimeError):
    pass


class Teclado:
    def __enter__(self):
        ifaces = {d["usage_page"]: d["path"] for d in listar_interfaces()}
        if CONTROLE_PAGE not in ifaces or DADOS_PAGE not in ifaces:
            raise SystemExit(
                "Teclado não encontrado pelo cabo.\n"
                "Ligue o S75 Pro no Mac com o cabo USB-C (de preferência direto no "
                "Mac, sem hub) e coloque ele no modo com fio.\n"
                "Bluetooth e o receptor 2.4G não deixam mexer na tela.")
        self.ctl = _Dev(ifaces[CONTROLE_PAGE])
        self.dados = _Dev(ifaces[DADOS_PAGE])
        self._esvaziar()
        return self

    def __exit__(self, *exc):
        self.ctl.close()
        self.dados.close()

    def _esvaziar(self) -> None:
        # O firmware guarda respostas antigas numa fila; sem esvaziar, a
        # leitura seguinte devolve a resposta de um comando anterior.
        for _ in range(6):
            self.ctl.get_feature()
            time.sleep(0.005)
        while self.dados.read(64, 50):
            pass

    def comando(self, corpo: bytes, espera: float = 0.05, tentativas: int = 1) -> bytes:
        resp = b""
        for _ in range(tentativas):
            for _ in range(6):
                self.ctl.get_feature()
                time.sleep(0.005)
            self.ctl.send_feature(corpo + bytes(64 - len(corpo)))
            time.sleep(espera)
            resp = self.ctl.get_feature()
            if len(resp) > 3 and resp[3] != 0xFF:
                return resp
            time.sleep(0.1)
        raise ComandoRecusado("o teclado recusou o comando %s (resposta %s)"
                              % (corpo[:2].hex(" "), resp[:8].hex(" ")))

    def enviar_tela(self, stream: bytes, progresso=None) -> None:
        assert len(stream) % BLOCO == 0
        n = len(stream) // BLOCO
        # O primeiro comando depois de abrir costuma ser recusado à toa.
        self.comando(bytes([0x04, 0x18]), espera=0.2, tentativas=4)          # inicia
        self.comando(bytes([0x04, 0x72, 1, 0, 0, 0, 0, 0, n & 0xFF, n >> 8]))  # quantos blocos
        for i in range(n):
            self.dados.write(stream[i * BLOCO:(i + 1) * BLOCO])
            self.dados.read(64, 1000)  # confirmação do bloco (01 5a 02 ...)
            if progresso:
                progresso(i + 1, n)
        # Só aplica depois de mandar TODOS os blocos.
        self.comando(bytes([0x04, 0x02]), espera=0.1)


# ---------------------------------------------------------------- imagem --

LARGURA, ALTURA = 135, 240          # tela em pé
BYTES_QUADRO = LARGURA * ALTURA * 2  # RGB565
CABECALHO = 256
BLOCO = 4096


def quadro_rgb565(img) -> bytes:
    """Converte um quadro RGB 135x240 para RGB565 little-endian."""
    rgb = img.tobytes()
    out = bytearray(BYTES_QUADRO)
    j = 0
    for i in range(0, len(rgb), 3):
        v = ((rgb[i] & 0xF8) << 8) | ((rgb[i + 1] & 0xFC) << 3) | (rgb[i + 2] >> 3)
        out[j] = v & 0xFF
        out[j + 1] = v >> 8
        j += 2
    return bytes(out)


EXT_VIDEO = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".wmv", ".flv"}


def ler_tempo(txt: str) -> float:
    """Aceita '83', '1:23', '0:01:23' ou '1:23.5' e devolve segundos."""
    seg = 0.0
    for parte in str(txt).strip().split(":"):
        seg = seg * 60 + float(parte.replace(",", "."))
    return seg


def _ffmpeg() -> str:
    import shutil
    for c in (shutil.which("ffmpeg"), "/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
        if c and Path(c).exists():
            return c
    sys.exit("Para usar vídeo é preciso o ffmpeg. Instale com:  brew install ffmpeg")


def quadros_de_video(caminho: Path, inicio: float, duracao: float, fps: float,
                     ajuste: str, girar: int):
    """Extrai quadros já em 135x240 RGB usando o ffmpeg."""
    import subprocess
    from PIL import Image

    filtros = ["fps=%g" % fps]
    # rotação no sentido anti-horário, igual ao --girar das imagens
    filtros += {90: ["transpose=2"], 180: ["transpose=2,transpose=2"],
                270: ["transpose=1"]}.get(girar, [])
    if ajuste == "cover":
        filtros.append("scale=%d:%d:force_original_aspect_ratio=increase:flags=lanczos,"
                       "crop=%d:%d" % (LARGURA, ALTURA, LARGURA, ALTURA))
    else:
        filtros.append("scale=%d:%d:force_original_aspect_ratio=decrease:flags=lanczos,"
                       "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:black" % (LARGURA, ALTURA, LARGURA, ALTURA))
    cmd = [_ffmpeg(), "-v", "error", "-ss", str(inicio), "-t", str(duracao),
           "-i", str(caminho), "-an", "-vf", ",".join(filtros),
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        sys.exit("O ffmpeg não conseguiu ler o vídeo:\n" + r.stderr.decode(errors="replace"))
    tam = LARGURA * ALTURA * 3
    quadros = [Image.frombytes("RGB", (LARGURA, ALTURA), r.stdout[i:i + tam])
               for i in range(0, len(r.stdout) - tam + 1, tam)]
    if not quadros:
        sys.exit("Nenhum quadro extraído. O início (%gs) passou do fim do vídeo?" % inicio)
    return quadros


def montar_stream(quadros_img, atrasos_ms, previa: Path | None):
    if previa:
        if len(quadros_img) == 1:
            quadros_img[0].save(previa.with_suffix(".png"))
        else:
            quadros_img[0].save(previa, save_all=True, append_images=quadros_img[1:],
                                duration=atrasos_ms, loop=0)
    cab = bytearray(CABECALHO)
    cab[0] = len(quadros_img)
    for i, ms in enumerate(atrasos_ms):
        cab[1 + i] = max(1, min(255, round(ms / 2)))  # unidade ~2 ms
    dados = bytes(cab) + b"".join(quadro_rgb565(q) for q in quadros_img)
    blocos = -(-len(dados) // BLOCO)
    return dados + bytes(blocos * BLOCO - len(dados))


def preparar_video(caminho: Path, max_quadros: int, ajuste: str, girar: int,
                   previa: Path | None, inicio: float, duracao: float, fps: float | None):
    # Sem fps definido: até 15 por segundo, sem passar do limite de quadros.
    if not fps:
        fps = min(15.0, max_quadros / duracao)
    fps = max(1.0, min(fps, 50.0))  # atraso mínimo de ~20 ms por quadro
    quadros = quadros_de_video(caminho, inicio, duracao, fps, ajuste, girar)[:max_quadros]
    atrasos = [1000.0 / fps] * len(quadros)
    return montar_stream(quadros, atrasos, previa), len(quadros), fps


def preparar(caminho: Path, max_quadros: int, ajuste: str, girar: int,
             previa: Path | None):
    from PIL import Image, ImageOps, ImageSequence

    img = Image.open(caminho)
    total = getattr(img, "n_frames", 1)
    # Se o GIF tiver mais quadros que o limite, pula quadros de forma
    # uniforme (e soma os tempos) para manter a velocidade da animação.
    passo = max(1, -(-total // max_quadros))
    quadros_img, atrasos_ms = [], []
    for idx, q in enumerate(ImageSequence.Iterator(img)):
        dur = q.info.get("duration", 100) or 100
        if idx % passo:
            if atrasos_ms:
                atrasos_ms[-1] += dur
            continue
        rgb = q.convert("RGB")
        if girar:
            rgb = rgb.rotate(girar, expand=True)
        if ajuste == "cover":
            rgb = ImageOps.fit(rgb, (LARGURA, ALTURA), Image.LANCZOS)
        else:
            rgb = ImageOps.pad(rgb, (LARGURA, ALTURA), Image.LANCZOS, color=(0, 0, 0))
        quadros_img.append(rgb)
        atrasos_ms.append(dur)
        if len(quadros_img) >= max_quadros:
            break
    return montar_stream(quadros_img, atrasos_ms, previa), len(quadros_img), total


# ------------------------------------------------------------------- cli --

def main() -> None:
    ap = argparse.ArgumentParser(description="Envia GIF/imagem para a tela do AULA S75 Pro.")
    ap.add_argument("arquivo", nargs="?", type=Path, help="GIF, PNG, JPG...")
    ap.add_argument("--max-quadros", type=int, default=60,
                    help="limite de quadros (padrão 60; máx. 255). Mais quadros = envio mais lento")
    ap.add_argument("--ajuste", choices=["cover", "contain"], default="cover",
                    help="cover = corta para preencher a tela (padrão); contain = cabe inteiro com faixas pretas")
    ap.add_argument("--girar", type=int, choices=[0, 90, 180, 270], default=0,
                    help="gira a imagem antes (útil para GIF deitado)")
    ap.add_argument("--inicio", default="0",
                    help="vídeo: de onde começar, ex. 83 ou 1:23 (padrão 0)")
    ap.add_argument("--duracao", type=float, default=4.0,
                    help="vídeo: quantos segundos pegar (padrão 4)")
    ap.add_argument("--fps", type=float, default=None,
                    help="vídeo: quadros por segundo (padrão: até 15, respeitando --max-quadros)")
    ap.add_argument("--so-previa", action="store_true",
                    help="só gera a prévia de como vai ficar, sem enviar")
    ap.add_argument("--listar", action="store_true", help="lista as interfaces USB do teclado")
    a = ap.parse_args()

    if a.listar:
        ifaces = listar_interfaces()
        if not ifaces:
            print("Nenhuma interface 0c45:800a encontrada (o teclado está no cabo?).")
        for d in ifaces:
            print("interface %d  usage_page=0x%04x usage=0x%02x  %s"
                  % (d["iface"], d["usage_page"], d["usage"], d["produto"]))
        return
    if not a.arquivo:
        ap.error("informe o arquivo do GIF")
    if not a.arquivo.exists():
        sys.exit("Arquivo não encontrado: %s" % a.arquivo)

    max_q = max(1, min(255, a.max_quadros))
    previa = a.arquivo.with_name(a.arquivo.stem + "-previa-s75.gif")
    print("Preparando %s ..." % a.arquivo.name)
    if a.arquivo.suffix.lower() in EXT_VIDEO:
        if a.duracao <= 0:
            sys.exit("--duracao precisa ser maior que zero")
        inicio = ler_tempo(a.inicio)
        stream, n, fps = preparar_video(a.arquivo, max_q, a.ajuste, a.girar, previa,
                                        inicio, a.duracao, a.fps)
        origem = "trecho de %gs a partir de %gs, %g quadros/s" % (a.duracao, inicio, round(fps, 1))
    else:
        stream, n, total = preparar(a.arquivo, max_q, a.ajuste, a.girar, previa)
        origem = "de %d no original" % total
    blocos = len(stream) // BLOCO
    print("  %d quadro(s) (%s), %d blocos, ~%d s para enviar"
          % (n, origem, blocos, round(blocos * 0.11)))
    print("  prévia salva em: %s" % (previa if n > 1 else previa.with_suffix(".png")))
    if a.so_previa:
        return

    with Teclado() as kb:
        inicio = time.time()

        def prog(i, tot):
            pct = i * 100 // tot
            barra = "#" * (pct // 4) + "-" * (25 - pct // 4)
            print("\r  enviando [%s] %3d%%  (%d/%d)" % (barra, pct, i, tot), end="", flush=True)

        try:
            kb.enviar_tela(stream, prog)
        except ComandoRecusado as e:
            print()
            sys.exit("Falhou: %s.\nDesconecte e conecte o cabo e tente de novo." % e)
        print("\nPronto em %.0f s. O GIF já deve aparecer na tela." % (time.time() - inicio))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nCancelado. Se a tela ficou estranha, é só enviar um GIF de novo.")
