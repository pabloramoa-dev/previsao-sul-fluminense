# Banco do radar colaborativo e dos vídeos da DM

O bot de DM do @previsaosulflu (serviço `previsaosulflu-dm` no Render) guarda
quatro tabelas num Postgres:

| Tabela | O que guarda | Quanto tempo importa |
|---|---|---|
| `relatos` | bairro + condição que os seguidores mandam (CHUVA, SOL...), com o usuário só em hash | o resumo usa as últimas 3 h; o resto é histórico |
| `videos_dm` | vídeos que seguidores mandaram na DM, dados do local e a autorização de publicar | 30 dias (o código apaga depois disso) |
| `webhook_eventos` | ids de mensagens já respondidas, para não responder duas vezes | só evita repetição |
| `contextos_dm` | o bairro da conversa, por 10 minutos | minutos |

Sem banco o bot não cai: ele passa a guardar tudo na memória. Mas o serviço
grátis do Render dorme depois de 15 minutos sem acesso, e a memória se perde.
Aí somem a lista de vídeos para aprovar e as autorizações, e o bot pode
responder a mesma mensagem duas vezes.

## Por que trocar

O banco grátis do Render (`previsaosulflu-radar`) vence 30 dias depois de
criado. O aviso do Render diz que ele para em **21/01/2027** e, sem plano pago,
é apagado depois de um prazo extra (14 dias, pela documentação do Render).

## Troca para o Neon (grátis, não vence)

Plano grátis do Neon: 1 GB por projeto, 100 horas de computação por mês,
o banco dorme depois de 5 minutos parado e acorda sozinho na próxima consulta.

1. **Neon (Pablo):** criar a conta grátis e um projeto `previsaosulflu-radar`,
   região AWS US East 2 (Ohio, a mesma do Render), Postgres na mesma versão
   do banco do Render ou mais nova. Copiar a *connection string* direta
   (sem `-pooler` no endereço).
2. **Render (Pablo):** abrir o banco `previsaosulflu-radar` > Connect >
   *External Database URL* e copiar.
3. **GitHub (Pablo):** em Settings > Secrets and variables > Actions, criar
   `RADAR_DB_ORIGEM` (endereço do passo 2) e `RADAR_DB_DESTINO` (do passo 1).
4. **Actions:** rodar *Banco do radar — copiar do Render para o Neon* com
   `conferir`. Se as contagens aparecerem, rodar de novo com `copiar`.
5. **Render (Pablo):** no serviço `previsaosulflu-dm` > Environment, trocar
   `DATABASE_URL` pelo endereço do Neon e salvar. O serviço reinicia.
6. **Conferir:** abrir `/ping` do serviço. Em `radar`, `database` precisa dizer
   `ok`. Mandar um relato de teste pela DM e ver que ele aparece.
7. **Depois que funcionar:** aplicar a mudança no `render.yaml` (branch
   `banco-radar-neon-render-yaml`), para o Blueprint não pedir outro banco no
   Render, e apagar o secret `RADAR_DB_ORIGEM`. O banco antigo não precisa ser
   apagado: o Render faz isso sozinho depois do prazo.

O script `scripts/migrar_banco_radar.sh` não apaga nada no Render, recusa
copiar se o banco novo já tiver as tabelas e só mostra contagens no log.
