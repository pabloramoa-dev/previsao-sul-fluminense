"""Persiste recibos por comparação de SHA, preservando alterações concorrentes."""
import base64
import json
import os
import time
from pathlib import Path
import requests

def mesclar(remoto, local):
    for chave, valores in local.items():
        atual = remoto.setdefault(chave, {})
        for campo, valor in valores.items():
            if campo in ('REELS', 'STORIES') and atual.get(campo) and atual[campo] != valor:
                historico = atual.setdefault(campo + '_historico', [])
                for item in (atual[campo], valor):
                    if item not in historico: historico.append(item)
            elif campo == 'avisos_chaves':
                atual[campo] = sorted(set(atual.get(campo, [])) | set(valor))
            elif valor and not atual.get(campo):
                atual[campo] = valor
    return remoto

def main():
    p = Path('data/alertas_14h_publicados.json')
    local = json.loads(p.read_text())
    url = 'https://api.github.com/repos/' + os.environ['GITHUB_REPOSITORY'] + '/contents/' + str(p)
    headers = {'Authorization': 'Bearer ' + os.environ['GH_TOKEN'], 'Accept': 'application/vnd.github+json'}
    for tentativa in range(5):
        r = requests.get(url, headers=headers, params={'ref':'main'}, timeout=30)
        r.raise_for_status(); obj = r.json()
        remoto = json.loads(base64.b64decode(obj['content']))
        anterior = json.dumps(remoto, sort_keys=True)
        combinado = mesclar(remoto, local)
        if json.dumps(combinado, sort_keys=True) == anterior: return
        conteudo = json.dumps(combinado, ensure_ascii=False, indent=2) + '\n'
        r = requests.put(url, headers=headers, json={'branch':'main', 'sha':obj['sha'], 'message':'Preserva recibos de alertas [skip ci]', 'content':base64.b64encode(conteudo.encode()).decode()}, timeout=30)
        if r.status_code in (409,422):
            time.sleep(2 + tentativa); continue
        r.raise_for_status(); p.write_text(conteudo); return
    raise RuntimeError('Conflito persistente ao salvar recibos; preservar artefato antes de retomar')

if __name__ == '__main__': main()
