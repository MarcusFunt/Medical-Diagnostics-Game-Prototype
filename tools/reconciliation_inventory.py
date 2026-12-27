"""Read-only inventory of local branches and worktrees against a selected baseline."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import subprocess


def git(repo, *args, optional=False):
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, env=env)
    if result.returncode and not optional:
        raise RuntimeError(result.stderr.decode("utf-8", "replace").strip())
    return None if result.returncode else result.stdout.decode("utf-8", "replace")


def label(path):
    parts = PurePosixPath(path.replace("\\", "/")).parts
    if ".codex" in parts:
        return "codex/" + parts[parts.index(".codex") + 2]
    return parts[-1] if parts else path


def status_counts(raw):
    entries = iter(raw.split("\0"))
    counts = {"tracked": 0, "untracked": 0}
    for entry in entries:
        if not entry:
            continue
        code = entry[:2]
        counts["untracked" if code == "??" else "tracked"] += 1
        if "R" in code or "C" in code:
            next(entries, None)
    return counts


def inventory(repo, base, remote):
    base_sha = git(repo, "rev-parse", "--verify", base + "^{commit}").strip()

    def divergence(sha):
        counts = git(repo, "rev-list", "--left-right", "--count",
                     base_sha + "..." + sha, optional=True)
        if counts is None:
            return None
        behind, ahead = map(int, counts.split())
        return {"behind": behind, "ahead": ahead}

    refs = []
    raw = git(repo, "for-each-ref", "--format=%(refname)%09%(objectname)",
              "refs/heads", "refs/remotes")
    for line in raw.splitlines():
        ref, sha = line.split("\t")
        refs.append({"ref": ref, "sha": sha, "divergence": divergence(sha)})

    trees = []
    raw = git(repo, "worktree", "list", "--porcelain", "-z")
    for block in raw.split("\0\0"):
        fields = {}
        for item in block.split("\0"):
            if item:
                key, _, value = item.partition(" ")
                fields[key] = value
        if "worktree" not in fields:
            continue
        path = fields["worktree"]
        status = git(path, "status", "--porcelain=v1", "-z",
                     "--untracked-files=all", optional=True)
        trees.append({"name": label(path), "head": fields.get("HEAD"),
                      "branch": fields.get("branch"), "detached": "detached" in fields,
                      "status": status_counts(status) if status is not None else None,
                      "divergence": divergence(fields["HEAD"]) if fields.get("HEAD") else None})

    result = {"base": base_sha, "refs": refs, "worktrees": trees}
    if remote:
        result["remote_heads"] = [
            {"sha": line.split("\t")[0], "ref": line.split("\t")[1]}
            for line in git(repo, "ls-remote", "--heads", remote).splitlines()
        ]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--remote", help="Also read current remote heads with ls-remote")
    args = parser.parse_args()
    print(json.dumps(inventory(args.repo, args.base, args.remote), indent=2))


if __name__ == "__main__":
    main()
