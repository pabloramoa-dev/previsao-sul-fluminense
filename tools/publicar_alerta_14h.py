"""Uma edição por dia; resultado incerto bloqueia reexecução automática."""
import argparse
import json
import os
from pathlib import Path
from datetime import datetime
import localizacao_capital
from tools.limite_diario import reservar, dia_local, conferir_dia, TZ
from urllib.parse import urlsplit
from tools.alerta_14h import validar
from reels.postar_reel import _post, esperar_container, publicar_com_retentativa, validar_legenda

ESTADO = Path('data/alertas_14h_publicados.json')

def publicar(rel, url, legenda, capa_url):
    validar(rel)
    validar_legenda(legenda)
    parsed = urlsplit(capa_url)
    if parsed.scheme != 'https' or not parsed.netloc or not parsed.path.lower().endswith(('.jpg', '.jpeg')):
        raise ValueError('Reel de alerta exige URL HTTPS de capa JPG pública')
    uid, token = os.environ['IG_USER_ID'], os.environ['IG_TOKEN']
    estado = json.loads(ESTADO.read_text()) if ESTADO.exists() else {}
    agora = datetime.now(TZ)
    dia = dia_local(agora)
    if rel['data'] != dia:
        raise ValueError('Consulta não pertence ao dia local da publicação')
    if not reservar(estado, agora, uid):
        return False
    chave_publicacao = dia + ':resumo-diario'
    recibo = estado.setdefault(chave_publicacao, {'data': dia, 'reservado_em': agora.isoformat()})
    if rel.get('avisos_chaves'):
        recibo['avisos_chaves'] = rel['avisos_chaves']
    def salvar():
        ESTADO.parent.mkdir(parents=True, exist_ok=True)
        temp = ESTADO.with_suffix('.tmp')
        temp.write_text(json.dumps(estado, ensure_ascii=False, indent=2))
        temp.replace(ESTADO)
    salvar()
    for tipo in ('REELS', 'STORIES'):
        conferir_dia(dia)
        if recibo.get(tipo): continue
        # Persiste o container antes de publicar: reexecuções consultam o estado da Meta.
        chave = tipo + '_container'
        if not recibo.get(chave):
            corpo = dict(media_type=tipo, video_url=url, access_token=token)
            if tipo == 'REELS': corpo.update(caption=legenda, share_to_feed='true',is_ai_generated='true', cover_url=capa_url)
            recibo[chave] = localizacao_capital.criar(lambda c: _post(f'{uid}/media', c), corpo)['id']
            salvar()
        from reels.postar_reel import _get
        status = _get(recibo[chave], {'fields': 'status_code', 'access_token': token})
        if status.get('status_code') == 'PUBLISHED':
            recibo[tipo] = {'container_publicado': recibo[chave]}
        else:
            esperar_container(recibo[chave], token)
            conferir_dia(dia)
            pub = publicar_com_retentativa(uid, recibo[chave], token, tentativas=1)
            if not pub.get('id'): raise RuntimeError('Meta não confirmou a publicação')
            recibo[tipo] = pub['id']
        salvar()
        print(f'{tipo}: publicação confirmada')
    # Facebook só recebe a edição que passou pela mesma reserva diária.
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
            print('video_url=' + url, file=output)
            print('dedupe_key=alerta-diario-' + dia, file=output)
    return True

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--consulta', required=True)
    ap.add_argument('--video', required=True)
    ap.add_argument('--legenda', required=True)
    ap.add_argument('--capa', required=True, help='URL HTTPS pública de CAPA_ALERTA.jpg')
    a = ap.parse_args()
    publicar(json.loads(Path(a.consulta).read_text()), a.video, Path(a.legenda).read_text(), a.capa)
