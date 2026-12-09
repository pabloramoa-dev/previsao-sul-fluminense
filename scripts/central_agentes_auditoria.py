"""Central de previsões: auditoria somente leitura de metadados do GitHub."""
import json
import os
import re
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

OWNER = "pabloramoa-dev"
REPOS = ("previsaovr-instagram", "previsao-sul-fluminense", "previsao-rj",
         "o-tempo-sp", "previsao-bsb", "previsao-pr", "previsao-rs",
         "previsaomg", "previsaobahia")
BRT = timezone(timedelta(hours=-3))
ROLES = {
    "Publicação": r"reels?|publica|postar|juarez|card_amanha|instagram|facebook",
    "Meteorologia": r"alerta|meteor|radar|eventos_bruscos",
    "Qualidade": r"qa[-_]|validar|testes|verificar",
    "Segurança": r"token|security|gitleaks",
    "Manutenção": r"resgate|ci[.]|testes|cross-channel",
}
EXCLUDE = r"piloto|teste[-_]|previa|promo|comunicado|serra|evento|limpeza|reenviar"

def api(path):
    headers = {"Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "central-previsoes-audit"}
    token = os.environ.get("GH_TOKEN")
    for auth in ([True, False] if token else [False]):
        h = dict(headers)
        if auth:
            h["Authorization"] = "Bearer " + token
        try:
            with urlopen(Request("https://api.github.com/" + path, headers=h), timeout=15) as response:
                return json.load(response)
        except HTTPError as e:
            if auth and e.code in (401, 403, 404):
                continue
            raise
    raise RuntimeError("API inacessível")

def classify(run):
    if run.get("status") != "completed":
        return "PENDENTE"
    c = run.get("conclusion")
    if c == "success":
        return "WORKFLOW_OK"
    if c in ("failure", "timed_out", "action_required", "startup_failure"):
        return "FALHA"
    return "REVISAR"

def report(repo, now):
    base = f"repos/{OWNER}/{repo}/actions"
    workflows = api(base + "/workflows?per_page=100")
    # Janela em UTC, incluindo os últimos dois dias para detectar atrasos.
    since = (now - timedelta(days=2)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    runs = api(base + "/runs?per_page=100&created=%3E%3D" + since)
    ws = [w for w in workflows["workflows"] if w.get("state") == "active"]
    latest = {}
    for run in runs["workflow_runs"]:
        wid = run.get("workflow_id")
        if wid not in latest or run.get("created_at", "") > latest[wid].get("created_at", ""):
            latest[wid] = run
    groups = {}
    for role, pattern in ROLES.items():
        rows = []
        for w in ws:
            path = w.get("path", "").split("/")[-1].lower()
            if not re.search(pattern, path) or re.search(EXCLUDE, path) or "central-agentes" in path:
                continue
            run = latest.get(w["id"])
            if not run:
                status = "SEM_EXECUCAO_NA_AMOSTRA"
            else:
                status = classify(run)
            rows.append({"workflow": path, "status": status,
                         "created_at": run.get("created_at") if run else None,
                         "run_id": run.get("id") if run else None})
        groups[role] = rows
    return {"repo": repo, "roles": groups,
            "amostra_incompleta": workflows.get("total_count", 0) > len(workflows["workflows"])
                or runs.get("total_count", 0) > len(runs["workflow_runs"])}

def main():
    now = datetime.now(BRT)
    reports = []
    lines = ["# Central de previsões — auditoria", "",
             now.isoformat(timespec="minutes"), "",
             "Somente leitura. Sucesso de workflow NÃO confirma publicação no Instagram.",
             "Alertas sem publicação podem ser normais. Classificação inicial por nome de arquivo.",
             "Dados insuficientes ou antigos exigem revisão; não significam falha automaticamente.", ""]
    for repo in REPOS:
        try:
            data = report(repo, now)
            reports.append(data)
            lines += [f"## {repo}", ""]
            if data["amostra_incompleta"]:
                lines += ["Amostra limitada: revisar paginação.", ""]
            for role, rows in data["roles"].items():
                lines.append(f"**{role}**")
                if not rows:
                    lines.append("- Não identificado automaticamente.")
                for row in rows:
                    url = f"https://github.com/{OWNER}/{repo}/actions/runs/{row['run_id']}"
                    stamp = row["created_at"] or "sem data"
                    label = row["workflow"] + " — " + row["status"] + " — " + stamp
                    if row["run_id"]:
                        lines.append(f"- [{label}]({url})")
                    else:
                        lines.append("- " + label)
                lines.append("")
        except (HTTPError, URLError, TimeoutError, ValueError, KeyError, RuntimeError) as e:
            reports.append({"repo": repo, "erro": type(e).__name__, "http": getattr(e, "code", None)})
            lines += [f"## {repo}", "", "INDETERMINADO — consulta indisponível; revisar acesso.", ""]
    lines += ["## Supervisor", "",
              "Não foram executadas publicações, reenvios, mudanças de código nem chamadas à Meta.",
              "Falhas devem ser revisadas antes de qualquer reexecução. Não repetir em caso de autenticação, bloqueio ou dúvida sobre publicação anterior."]
    text = "\n".join(lines) + "\n"
    with open("central-relatorio.json", "w", encoding="utf-8") as f:
        json.dump({"timestamp": now.isoformat(), "repos": reports}, f, ensure_ascii=False, indent=2)
    with open("central-relatorio.md", "w", encoding="utf-8") as f:
        f.write(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(text)
    else:
        print(text)

if __name__ == "__main__":
    main()
