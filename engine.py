import os
from pathlib import Path
from .backup import backup_file, new_backup_dir, restore_backup
from .manifest import load_manifest
from .paths import expand_target
from .state import empty_state, load_state, save_state


def build_plan(manifest: dict, profile_dir: Path, home: Path) -> list[dict]:
    plan = []
    for item in manifest["files"]:
        source = (profile_dir / item["source"]).resolve()
        target = expand_target(item["target"], home)
        plan.append(
            {"source": source, "target": target, "kind": classify(source, target)}
        )
    return plan


def classify(source: Path, target: Path) -> str:
    if target.is_symlink():
        if target.resolve() == source:
            return "ours"
        return "conflict"
    if target.exists():
        return "conflict"
    return "free"


def activate(
    profiles_dir: Path, name: str, home: Path, dry_run: bool = False
) -> dict:
    profile_dir = profiles_dir / name
    manifest = load_manifest(profiles_dir, name)
    state = load_state(home)
    plan = build_plan(manifest, profile_dir, home)

    report = {
        "profile": name,
        "dry_run": dry_run,
        "removed": 0,
        "linked": 0,
        "backed_up": 0,
        "unchanged": 0,
        "plan": plan,
    }

    if dry_run:
        for action in plan:
            if action["kind"] == "ours":
                report["unchanged"] += 1
            else:
                report["linked"] += 1
                if action["kind"] == "conflict":
                    report["backed_up"] += 1
        return report

    if state["active_profile"] is not None:
        report["removed"] = _remove_links(state, home)
        state = _after_unlink(state)

    backup_dir = state["backup"]["dir"] if state.get("backup") else None
    backed_up = list(state["backup"]["files"]) if state.get("backup") else []
    links = []

    for action in plan:
        target = action["target"]
        kind = classify(action["source"], target)

        if kind == "ours":
            report["unchanged"] += 1
        else:
            if kind == "conflict":
                if backup_dir is None:
                    backup_dir = str(new_backup_dir(home))
                rel = backup_file(target, Path(backup_dir), home)
                backed_up.append(rel)
                report["backed_up"] += 1

            target.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(action["source"], target)
            report["linked"] += 1

        links.append(str(target))

    state["active_profile"] = name
    state["links"] = links
    state["backup"] = (
        {"dir": backup_dir, "files": backed_up} if backed_up else None
    )
    save_state(home, state)
    return report


def rollback(home: Path) -> dict:
    state = load_state(home)
    if state["active_profile"] is None and not state.get("backup"):
        return {"removed": 0, "restored": 0}

    removed = _remove_links(state, home)
    restored = 0
    if state.get("backup"):
        restored = restore_backup(
            Path(state["backup"]["dir"]), home, state["backup"]["files"]
        )

    save_state(home, empty_state())
    return {"removed": removed, "restored": restored}


def status(home: Path) -> dict:
    state = load_state(home)
    broken = []
    for link in state["links"]:
        path = Path(link)
        if not path.is_symlink() or not path.exists():
            broken.append(link)

    return {
        "active_profile": state["active_profile"],
        "links": list(state["links"]),
        "broken": broken,
        "has_backup": bool(state.get("backup")),
    }


def diff_profiles(
    profiles_dir: Path, name_a: str, name_b: str, home: Path
) -> dict:
    targets_a = _targets_of(profiles_dir, name_a, home)
    targets_b = _targets_of(profiles_dir, name_b, home)
    return {
        "only_a": sorted(targets_a - targets_b),
        "only_b": sorted(targets_b - targets_a),
        "common": sorted(targets_a & targets_b),
    }


def _targets_of(profiles_dir: Path, name: str, home: Path) -> set[str]:
    manifest = load_manifest(profiles_dir, name)
    return {str(expand_target(it["target"], home)) for it in manifest["files"]}


def _remove_links(state: dict, home: Path) -> int:
    removed = 0
    for link in state["links"]:
        path = Path(link)
        if path.is_symlink():
            path.unlink()
            removed += 1
    return removed


def _after_unlink(state: dict) -> dict:
    state["active_profile"] = None
    state["links"] = []
    return state