#!/usr/bin/env bash
# Copia o banco do radar colaborativo / videos da DM do @previsaosulflu
# de um Postgres para outro (Render -> Neon). Ver docs/BANCO_RADAR.md.
#
# Uso: ORIGEM=postgres://... DESTINO=postgres://... scripts/migrar_banco_radar.sh conferir|copiar
#   conferir: so conta as linhas na origem e testa a conexao com o destino.
#   copiar:   copia as tabelas; recusa se o destino ja tiver alguma delas.
#
# Nunca imprime conteudo das tabelas (os logs do repositorio sao publicos),
# so nomes de tabela e contagens. Nao apaga nada na origem.
set -euo pipefail

MODO="${1:-conferir}"
TABELAS=(relatos webhook_eventos contextos_dm videos_dm)

: "${ORIGEM:?defina ORIGEM (External Database URL do Render)}"
: "${DESTINO:?defina DESTINO (connection string do Neon)}"

# psql que para o script se a conexao falhar (em vez de fingir que a tabela nao existe)
q() {  # $1 = url, $2 = sql
  local r
  if ! r="$(psql "$1" -XtAq -v ON_ERROR_STOP=1 -c "$2")"; then
    echo "Nao consegui falar com um dos bancos. Confira o endereco no secret." >&2
    exit 10
  fi
  printf '%s' "$r"
}
existe() {  # $1 = url, $2 = tabela
  local r
  r="$(q "$1" "SELECT to_regclass('public.$2') IS NOT NULL")" || exit 10
  [ "$r" = "t" ]
}

contar() {  # $1 = url
  local url="$1" t n
  for t in "${TABELAS[@]}"; do
    if existe "$url" "$t"; then
      n="$(q "$url" "SELECT COUNT(*) FROM public.$t")"
      echo "  $t: $n linhas"
    else
      echo "  $t: (nao existe)"
    fi
  done
}

echo "Origem:"
contar "$ORIGEM"
echo "Destino:"
contar "$DESTINO"

if [ "$MODO" = "conferir" ]; then
  echo "Modo conferir: nada foi copiado."
  exit 0
fi
if [ "$MODO" != "copiar" ]; then
  echo "Modo desconhecido: $MODO (use conferir ou copiar)" >&2
  exit 2
fi

for t in "${TABELAS[@]}"; do
  if existe "$DESTINO" "$t"; then
    echo "O destino ja tem a tabela $t. Nada foi copiado, para nao misturar dados." >&2
    echo "Se o destino for um banco novo e vazio, confira se o endereco esta certo." >&2
    exit 3
  fi
done

args=()
for t in "${TABELAS[@]}"; do
  if existe "$ORIGEM" "$t"; then
    args+=(--table="public.$t")
  fi
done
if [ "${#args[@]}" -eq 0 ]; then
  echo "A origem nao tem nenhuma das tabelas. Nada a copiar." >&2
  exit 4
fi

declare -A ANTES
for t in "${TABELAS[@]}"; do
  if existe "$ORIGEM" "$t"; then
    ANTES[$t]="$(q "$ORIGEM" "SELECT COUNT(*) FROM public.$t")"
  fi
done

pg_dump "$ORIGEM" --no-owner --no-privileges --no-comments "${args[@]}" \
  | psql "$DESTINO" -X -q -v ON_ERROR_STOP=1 --single-transaction >/dev/null

echo "Copia feita. Conferindo:"
falhou=0
for t in "${!ANTES[@]}"; do
  b="$(q "$DESTINO" "SELECT COUNT(*) FROM public.$t")"
  echo "  $t: origem ${ANTES[$t]} antes da copia, destino $b"
  # A origem pode ganhar linhas durante a copia, entao o destino pode ter mais.
  if [ "$b" -lt "${ANTES[$t]}" ]; then
    falhou=1
  fi
done
if [ "$falhou" -ne 0 ]; then
  echo "O destino ficou com menos linhas que a origem. Nao troque o DATABASE_URL ainda." >&2
  exit 5
fi
echo "Tudo certo. O banco do Render nao foi alterado."
