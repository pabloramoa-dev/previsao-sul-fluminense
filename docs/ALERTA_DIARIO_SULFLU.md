# Resumo diário de alertas SulFlu

No máximo uma edição por dia em America/Sao_Paulo, agendada para 14h
(17h UTC), quando houver risco elegível. Reel e Story usam a mesma edição.
As previsões regulares das 6h e 18h seguem seus próprios workflows.

O radar externo publicava ocorrências e avisos por cidade/legenda, fora do
limite diário. O receptor publicar_radar.yml agora só registra o bloqueio,
sem credenciais ou publicador. O previsao-modelo também bloqueia o destino
previsaosulflu, protegendo reexecuções antigas que clonam seu publicador.

Avisos oficiais passam pela mesma reserva diária que os modelos. A ref
alerta-diario-<IG_USER_ID>-<data-BRT> é criada atomicamente antes da Meta;
novas cidades, gravidade, legenda e reexecução não liberam outra edição.
A publicação por push foi removida. O Facebook recebe apenas a edição que
passou pela reserva e foi confirmada no Instagram.

Uma resposta incerta ou falha parcial mantém a reserva. Conferir mídia,
containers e artifacts antes de recuperação manual; nunca apagar a reserva
para repetir às cegas. Uma falha pode deixar o Story pendente, mas não
libera outro Reel. A virada do dia bloqueia publicação da edição anterior.
A pontualidade do agendamento depende do GitHub Actions.

Evidência do incidente: run 50430125608 confirmou o Reel
17919665118663739 em 18/12/2026 às 23h13 BRT. O recibo foi incluído no
estado diário para impedir novo envio nessa data.
