"""Sculta project runner. Requires Python 3.11+, Git and Node.js."""
import argparse
import hashlib
import json
import lzma
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
SCULTA = ROOT / "sculta" / "bin" / "sculta.mjs"
WORK = ROOT / ".work"
CATALOG = json.loads((ROOT / "projects.json").read_text(encoding="utf-8"))
DEMO = {"path": "examples/demo"}
UV = ["uv", "run", "--python", "3.13"]
RUNNERS = {
    "python": [sys.executable, "-B"],
    "node": ["node"],
    "uv": UV,
    "cad": UV + ["--with", "cadquery-ocp-novtk==8.0.1.1.0",
                 "--with", "numpy==2.4.4", "python", "-B"],
}


def inside(base, name):
    path = (base / name).resolve()
    if not path.is_relative_to(base.resolve()):
        raise ValueError(f"路径超出项目目录 {name}")
    return path


def git(path, *args):
    return subprocess.check_output(["git", "-C", path, *args]).decode("utf-8").strip()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_inputs(folder, plan, restore=False):
    for name, expected in plan["inputs"].items():
        path = inside(folder, name)
        if name in plan.get("compressed", []):
            archive = inside(folder, name + ".xz")
            with lzma.open(archive) as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError(f"压缩原件校验失败 {archive}")
            if not path.exists():
                if not restore:
                    continue
                with lzma.open(archive) as source, path.open("xb") as out:
                    shutil.copyfileobj(source, out)
        if digest(path) != expected:
            raise ValueError(f"原件与设计基线不同，请复核接口和实体编号 {path}")
    print(f"输入校验通过 {len(plan['inputs'])} 份", flush=True)


def snapshot(folder, dest):
    # Include working edits but omit ignored caches, prior outputs and Git metadata.
    if not (folder / ".git").exists() and folder != ROOT / DEMO["path"]:
        raise ValueError(f"项目需使用独立 Git 仓库，请克隆项目或执行 git -C {folder} init")
    entries = subprocess.check_output([
        "git", "-C", folder, "ls-files", "-z", "--cached", "--others",
        "--exclude-standard", "--", "."
    ]).decode("utf-8").split("\0")
    for name in filter(None, entries):
        source = inside(folder, name)
        if source.is_file():
            target = inside(dest, name)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)


def run(args, cwd, log):
    print("+", *args, flush=True)
    with log.open("wb") as output:
        result = subprocess.run(args, cwd=cwd, stdout=output, stderr=subprocess.STDOUT)
    if result.returncode:
        print(log.read_text(encoding="utf-8", errors="replace")[-2400:], file=sys.stderr)
        raise RuntimeError(f"执行失败，详见 {log}")


def sculta_args(plan):
    # A single-part STEP uses the original default solid name.
    return ["node", SCULTA, "eval", "--strict",
            "--scene" if plan.get("scene", True) else "--critique"]


def prepare_cad(version, out):
    """Resolve CAD dependencies before modeling, then work from the uv cache."""
    offline = ["uv", "run", "--offline", *RUNNERS["cad"][2:]]
    probe = ["-c", "import OCP, numpy; print(OCP.__version__, numpy.__version__)"]
    log = out / "cad-environment.log"
    with log.open("wb") as stream:
        cached = subprocess.run([*offline, *probe], cwd=version, stdout=stream,
                                stderr=subprocess.STDOUT)
    if cached.returncode:
        run([*RUNNERS["cad"], *probe], version, log)
    return offline


def build(key, folder, plan):
    WORK.mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix=key + "-", dir=WORK))
    dest = out / folder.name
    print(f"独立构建目录 {out}", flush=True)
    snapshot(folder, dest)
    verify_inputs(dest, plan, restore=True)
    version = inside(dest, plan["version"])
    sources = {p.relative_to(dest).as_posix(): digest(p) for p in sorted(dest.rglob("*"))
               if p.is_file() and p.suffix in (".py", ".sculta", ".js", ".mjs", ".json", ".csv", ".html")}
    commit = subprocess.run(["git", "-C", folder, "rev-parse", "--verify", "--quiet", "HEAD"],
                            capture_output=True, text=True).stdout.strip()
    report = dict(project=key, base_commit=commit or None, inputs=plan["inputs"], sources=sources,
                  sculta=git(SCULTA.parent, "rev-parse", "HEAD"),
                  node=subprocess.check_output(["node", "--version"], text=True).strip())
    (out / "inputs.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    for sub in ("build", "parts"):
        (version / sub).mkdir(exist_ok=True)
    artifact = inside(version, plan["export"])
    run([*sculta_args(plan), "--out", artifact,
         "--render", "build/preview.png", "--view", "iso", "--size", "640",
         plan["source"]], version, out / "00-sculta.log")
    runners = RUNNERS.copy()
    if any(step[0] == "cad" for step in plan["steps"]):
        runners["cad"] = prepare_cad(version, out)
    for i, (runner, script, *args) in enumerate(plan["steps"], 1):
        inside(version, script)
        run([*runners[runner], script, *args], version, out / f"{i:02}-{Path(script).stem}.log")
    hashes = {}
    for name in plan["outputs"]:
        path = inside(version, name)
        if not path.is_file() or not path.stat().st_size:
            raise RuntimeError(f"未生成 {name}")
        hashes[name] = digest(path)
    report = dict(project=key, sculta=report["sculta"], outputs=hashes)
    (out / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"通过 {version}", flush=True)


def new_project(key, folder):
    if key in CATALOG or key == "demo" or folder.exists():
        raise ValueError(f"名称已使用，未覆盖 {folder}")
    folder.mkdir()
    for name in ("design.json", "bracket.sculta", "verify.py", "AGENTS.md", "README.md"):
        src = ROOT / DEMO["path"] / name
        text = src.read_text(encoding="utf-8").replace("workflow.py check demo", "workflow.py check " + key)
        text = text.replace("workflow.py build demo", "workflow.py build " + key)
        (folder / name).write_text(text, encoding="utf-8")
    shutil.copyfile(ROOT / "docs/record.md", folder / "DESIGN.md")
    (folder / ".gitignore").write_text(
        "build/\nparts/\n__pycache__/\nnode_modules/\n*.step\n*.stp\n*.glb\n*.zip\n.env*\n",
        encoding="utf-8")
    subprocess.run(["git", "init", "-b", "main", folder], check=True)
    print(f"私有工作目录已初始化，尚未创建远程仓库 {folder}")


def process(action, key, https=False):
    if not re.fullmatch(r"[\w-]+", key):
        raise ValueError("项目名请只使用字母、数字、汉字、下划线和连字符")
    info = DEMO if key == "demo" else CATALOG.get(key, {"path": key})
    folder = inside(ROOT, info["path"])
    if action == "new":
        new_project(key, folder)
        return
    if action == "clone":
        if key not in CATALOG:
            raise ValueError("只能克隆 projects.json 中列出的仓库")
        if folder.exists():
            raise ValueError(f"已有目录，未覆盖 {folder}")
        prefix = "https://github.com/" if https else "git@github.com:"
        url = prefix + info.get("owner", "ShenYuan-sean") + "/" + info["repo"] + ".git"
        subprocess.run(["git", "clone", url, folder], check=True)
        return
    if not (folder / "design.json").is_file():
        raise ValueError(f"缺少 {folder}/design.json，可执行 python workflow.py clone {key}")
    plan = json.loads((folder / "design.json").read_text(encoding="utf-8"))
    if action == "restore":
        verify_inputs(folder, plan, restore=True)
        return
    if not SCULTA.is_file():
        raise ValueError("缺少 Sculta，请执行 git submodule update --init sculta")
    if action == "build":
        verify_inputs(folder, plan)
        build(key, folder, plan)
    else:
        verify_inputs(folder, plan)
        version = inside(folder, plan["version"])
        subprocess.run([*sculta_args(plan), plan["source"]],
                       cwd=version, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "build", "clone", "restore", "new"])
    parser.add_argument("project", help="demo, " + ", ".join(CATALOG) + ", all 或本地项目目录名")
    parser.add_argument("--https", action="store_true", help="使用 HTTPS 克隆 GitHub 仓库")
    args = parser.parse_args()
    os.environ.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    os.environ.pop("PYTHONOPTIMIZE", None)
    if args.project != "all":
        process(args.action, args.project, args.https)
        return
    if args.action == "new":
        parser.error("all 为保留名")
    for key in CATALOG:
        path = inside(ROOT, CATALOG[key]["path"])
        if args.action == "clone" and path.exists():
            print("跳过已有目录", path)
            continue
        process(args.action, key, args.https)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
