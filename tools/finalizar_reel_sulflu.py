#!/usr/bin/env python3
"""Acabamento/QA de Reels SulFlu: gancho visual seguro, capa e duração de até 120s."""
import argparse
import json
import re
import subprocess
from pathlib import Path

ALVO_LUFS = -14.0          # volume usual das redes; antes saía perto de -20
PICO_LIMITE = 0.617        # -4,2 dBFS no limitador: sobra folga para o AAC
LARGURA, ALTURA = 1080, 1920
# Faixa segura: x=70..1010, y=315..630; fora do topo/rodapé do Instagram.
CAIXA = (64, 320, 952, 338)

def cmd(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout

def duracao(path):
    return float(cmd("ffprobe", "-v", "error", "-show_entries",
                     "format=duration", "-of", "default=noprint_wrappers=1:nokey=1",
                     str(path)).strip())

def medir_som(arquivo, filtro=""):
    """Volume integrado (LUFS) do áudio, com um filtro opcional antes da medição."""
    cadeia = (filtro + "," if filtro else "") + "ebur128"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(arquivo), "-map", "0:a:0",
                        "-af", cadeia, "-f", "null", "-"], capture_output=True, text=True, check=True)
    return float(re.findall(r"I:\s+(-?[\d.]+|-inf)\s+LUFS", r.stderr.split("Summary:")[-1])[-1])

def filtro_volume(arquivo, alvo=ALVO_LUFS):
    """Ganho fixo medido + limitador. Qualquer erro devolve "" e o som sai como antes."""
    def cadeia(g):
        return (f"volume={g:.2f}dB,aresample=192000,"
                f"alimiter=limit={PICO_LIMITE}:level=disabled,aresample=48000")
    try:
        medido = medir_som(arquivo)
        if not medido > -50:
            return ""
        ganho = alvo - medido
        for _ in range(3):        # o limitador come um pouco do ganho: corrige
            falta = alvo - medir_som(arquivo, cadeia(ganho))
            if abs(falta) < 0.2:
                break
            ganho += falta
        ganho = max(-12.0, min(12.0, ganho))
        print(f"[volume] {medido:.1f} LUFS -> alvo {alvo:.0f} (ganho {ganho:+.1f} dB)")
        return cadeia(ganho)
    except Exception as erro:  # noqa: BLE001
        print(f"[volume] não ajustado ({erro!r}); som original")
        return ""

def momento_da_capa(video, info):
    """Fim da abertura, com cidade, número e fatos já na tela."""
    if info.get("abre_com_alerta"):
        return 1.6
    try:
        pacote = json.loads(next(Path(video).parent.glob("work_*/pacote_hyperframes.json")).read_text(encoding="utf-8"))
        return max(0.35, pacote["cortes"][0] - 0.35)
    except (StopIteration, OSError, ValueError, KeyError, IndexError):
        return 0.35

def finalizar(video, metadata):
    video, metadata = Path(video), Path(metadata)
    info = json.loads(metadata.read_text(encoding="utf-8"))
    if any([CAIXA[0] < 60, CAIXA[1] < 250, CAIXA[0]+CAIXA[2] > 1020,
            CAIXA[1]+CAIXA[3] > 1550]):
        raise ValueError("Texto fora da área segura do Reel")
    antiga = duracao(video)
    if antiga <= 0:
        raise ValueError("MP4 sem duração")
    if antiga > 120:
        raise ValueError(f'Roteiro excede 120 segundos ({antiga:.1f}s)')
    alvo = antiga
    extensao = max(0.0, 20.5 - alvo)
    # A abertura é desenhada pelo motor (estudio/mapa_visual.py). Aqui só se
    # completa a duração mínima e se ajusta o som; a imagem não é recomprimida.
    if extensao > 0:
        imagem = ["-vf", f"tpad=stop_mode=clone:stop_duration={extensao:.3f}", "-c:v", "libx264",
                  "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30"]
    else:
        imagem = ["-c:v", "copy"]
    volume = filtro_volume(video)
    som = ",".join(x for x in (volume, f"apad=pad_dur={extensao+1:.3f}") if x)
    tmp = video.with_name("REEL.final.mp4")
    limite = max(20.5, alvo)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-map", "0:v:0", "-map", "0:a:0",
                    *imagem, "-af", som, "-t", f"{limite:.3f}",
                    "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart",
                    str(tmp)], check=True)
    tmp.replace(video)
    final = duracao(video)
    if not 20 <= final <= 120.05:
        raise ValueError(f"Reel fora de 20–120 segundos: {final:.2f}s")
    cap = video.with_name("CAPA.jpg")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{momento_da_capa(video, info):.2f}",
                    "-i", str(video), "-frames:v", "1", "-q:v", "3", str(cap)], check=True)
    resolucao = cmd("ffprobe", "-v", "error", "-select_streams", "v:0",
                    "-show_entries", "stream=width,height", "-of", "csv=p=0",
                    str(video)).strip()
    if resolucao != "1080,1920":
        raise ValueError(f"Resolução inválida: {resolucao}")
    qa = {"validado": True, "duracao_original_s": round(antiga, 2),
          "duracao_final_s": round(final, 2), "resolucao": resolucao,
          "capa": cap.name, "area_segura_px": CAIXA,
          "gancho": info["gancho"], "formato": info["formato"]}
    video.with_name("REEL.sulflu_quality.json").write_text(
        json.dumps(qa, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    return qa

if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--video", type=Path, required=True)
    a.add_argument("--meta", type=Path, required=True)
    args = a.parse_args()
    print(json.dumps(finalizar(args.video, args.meta), ensure_ascii=False))
