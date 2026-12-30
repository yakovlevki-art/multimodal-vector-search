# [AI: Claude Opus 5.6] Допоміжний сценарій, до складу програми не входить.
"""Створює репозиторій, Milestones, задачі та Kanban-дошку за tools/plan.json.

Перед запуском:  gh auth login --web -s project
Запуск:          python tools/setup_github.py
Повторний запуск безпечний: наявні об'єкти не дублюються.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = json.loads((ROOT / "tools" / "plan.json").read_text(encoding="utf-8"))

Q_PROJECTS = """query($login:String!){ user(login:$login){ id
  projectsV2(first:100){ nodes{ id number title url } } } }"""
Q_FIELDS = """query($id:ID!){ node(id:$id){ ... on ProjectV2 {
  fields(first:50){ nodes{ ... on ProjectV2SingleSelectField { id name options{ id name } } } }
  views(first:20){ nodes{ name layout } }
  items(first:100){ nodes{ id content{ ... on Issue { number } } } } } } }"""
M_CREATE = """mutation($owner:ID!,$repo:ID!,$title:String!){
  createProjectV2(input:{ownerId:$owner,repositoryId:$repo,title:$title}){ projectV2{ id number title url } } }"""
M_PUBLIC = """mutation($id:ID!,$text:String!){
  updateProjectV2(input:{projectId:$id,public:true,shortDescription:$text}){ projectV2{ id } } }"""
M_OPTIONS = """mutation($field:ID!,$opts:[ProjectV2SingleSelectFieldOptionInput!]!){
  updateProjectV2Field(input:{fieldId:$field,singleSelectOptions:$opts}){ projectV2Field{ ... on ProjectV2SingleSelectField { id } } } }"""
M_FIELD = """mutation($id:ID!,$name:String!,$opts:[ProjectV2SingleSelectFieldOptionInput!]!){
  createProjectV2Field(input:{projectId:$id,dataType:SINGLE_SELECT,name:$name,singleSelectOptions:$opts}){
    projectV2Field{ ... on ProjectV2SingleSelectField { id } } } }"""
M_VIEW = """mutation($id:ID!,$name:String!){
  createProjectV2View(input:{projectId:$id,name:$name,layout:BOARD_LAYOUT}){ clientMutationId } }"""
M_ADD = """mutation($id:ID!,$issue:ID!){
  addProjectV2ItemById(input:{projectId:$id,contentId:$issue}){ item{ id } } }"""
M_SET = """mutation($id:ID!,$item:ID!,$field:ID!,$opt:String!){
  updateProjectV2ItemFieldValue(input:{projectId:$id,itemId:$item,fieldId:$field,
    value:{singleSelectOptionId:$opt}}){ projectV2Item{ id } } }"""


def run(*cmd, body=None):
    r = subprocess.run(cmd, cwd=ROOT, text=True, encoding="utf-8", capture_output=True,
                       input=json.dumps(body) if body is not None else None)
    if r.returncode:
        raise RuntimeError(f"{' '.join(cmd[:4])}: {(r.stderr or r.stdout).strip()}")
    return r.stdout


def rest(method, path, body=None):
    extra = ["--input", "-"] if body is not None else []
    out = run("gh", "api", "-X", method, path, *extra, body=body)
    return json.loads(out) if out.strip() else None


def gql(query, **variables):
    out = json.loads(run("gh", "api", "graphql", "--input", "-", body={"query": query, "variables": variables}))
    if out.get("errors"):
        raise RuntimeError(out["errors"][0]["message"])
    return out["data"]


def options(rows):
    return [{"name": n, "color": c, "description": d} for n, c, d in rows]


def ensure_repo(login):
    full = f"{login}/{PLAN['repo']}"
    if not (ROOT / ".git").exists():
        run("git", "init", "-b", "main")
    run("git", "add", "-A")
    if run("git", "status", "--porcelain").strip():
        run("git", "commit", "-m", "Структура проєкту, ядро пошуку та тести")
    try:
        repo = rest("GET", f"repos/{full}")
        if "origin" not in run("git", "remote").split():
            run("git", "remote", "add", "origin", repo["clone_url"])
        run("git", "push", "-u", "origin", "HEAD:main")
    except RuntimeError as e:
        if "404" not in str(e):
            raise
        run("gh", "repo", "create", full, "--public", "--source", ".", "--push", "--description", PLAN["description"])
        repo = rest("GET", f"repos/{full}")
    return full, repo


def ensure_issues(full):
    have = {x["name"] for x in rest("GET", f"repos/{full}/labels?per_page=100")}
    for name, (color, text) in PLAN["labels"].items():
        if name not in have:
            rest("POST", f"repos/{full}/labels", {"name": name, "color": color, "description": text})
    stones = {m["title"]: m["number"] for m in rest("GET", f"repos/{full}/milestones?state=all&per_page=100")}
    numbers = []
    for title, due, text in PLAN["milestones"]:
        if title not in stones:
            body = {"title": title, "due_on": f"{due}T12:00:00Z", "description": "Критерій завершення. " + text}
            stones[title] = rest("POST", f"repos/{full}/milestones", body)["number"]
        numbers.append(stones[title])
    issues = {i["title"]: i for i in rest("GET", f"repos/{full}/issues?state=all&per_page=100")}
    result = []
    for title, label, sprint, status, hours, done in PLAN["tasks"]:
        issue = issues.get(title)
        if not issue:
            text = f"**Критерій завершення.** {done}\n\n**Оцінка часу.** {hours} год\n\n**Спринт.** {PLAN['sprints'][sprint - 1]}"
            issue = rest("POST", f"repos/{full}/issues",
                         {"title": title, "body": text, "labels": [label], "milestone": numbers[sprint - 1]})
            if status == "Done":
                rest("PATCH", f"repos/{full}/issues/{issue['number']}", {"state": "closed", "state_reason": "completed"})
        result.append((issue, sprint, status))
        print("  задача", issue["number"], title)
    return result


def ensure_project(login, repo, issues):
    user = gql(Q_PROJECTS, login=login)["user"]
    project = next((p for p in user["projectsV2"]["nodes"] if p["title"] == PLAN["project"]), None)
    if not project:
        project = gql(M_CREATE, owner=user["id"], repo=repo["node_id"], title=PLAN["project"])["createProjectV2"]["projectV2"]
        gql(M_PUBLIC, id=project["id"], text=PLAN["description"])
    pid = project["id"]

    def state():
        node = gql(Q_FIELDS, id=pid)["node"]
        fields = {f["name"]: f for f in node["fields"]["nodes"] if f}
        return node, fields

    node, fields = state()
    names = [s[0] for s in PLAN["statuses"]]
    if [o["name"] for o in fields["Status"]["options"]] != names:
        gql(M_OPTIONS, field=fields["Status"]["id"], opts=options(PLAN["statuses"]))
    if "Sprint" not in fields:
        rows = [(s, c, "") for s, c in zip(PLAN["sprints"], ("BLUE", "PURPLE", "PINK"))]
        gql(M_FIELD, id=pid, name="Sprint", opts=options(rows))
    if not any(v["layout"] == "BOARD_LAYOUT" for v in node["views"]["nodes"]):
        try:
            gql(M_VIEW, id=pid, name="Kanban")
        except RuntimeError as e:
            print("  Вигляд Board створіть вручну: View > Layout > Board.", e)

    node, fields = state()
    status_id = {o["name"]: o["id"] for o in fields["Status"]["options"]}
    sprint_id = {o["name"]: o["id"] for o in fields["Sprint"]["options"]}
    items = {i["content"]["number"]: i["id"] for i in node["items"]["nodes"] if i.get("content")}
    for issue, sprint, status in issues:
        if issue["number"] in items:
            continue  # картку вже додано, статус міг змінити автор
        item = gql(M_ADD, id=pid, issue=issue["node_id"])["addProjectV2ItemById"]["item"]["id"]
        gql(M_SET, id=pid, item=item, field=fields["Status"]["id"], opt=status_id[status])
        gql(M_SET, id=pid, item=item, field=fields["Sprint"]["id"], opt=sprint_id[PLAN["sprints"][sprint - 1]])
    return project["url"]


def main():
    for tool in ("git", "gh"):
        if not shutil.which(tool):
            sys.exit(f"Не знайдено {tool}. Встановіть: https://cli.github.com та https://git-scm.com")
    login = rest("GET", "user")["login"]
    print("Обліковий запис:", login)
    full, repo = ensure_repo(login)
    issues = ensure_issues(full)
    url = ensure_project(login, repo, issues)
    print("\nРепозиторій:", repo["html_url"])
    print("Kanban-дошка:", url)
    print("Milestones: ", repo["html_url"] + "/milestones")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as err:
        sys.exit(f"Помилка. {err}")
