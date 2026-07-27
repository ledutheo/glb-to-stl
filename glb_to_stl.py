#!/usr/bin/env python3
"""
glb-to-stl — batch convert .glb → .stl via Blender (RAM-friendly)

Standalone tool. No Meshy / project dependency.
Requires: Blender 3.x–5.x on PATH (or --blender /path/to/blender)

Usages:
  python3 glb_to_stl.py
  python3 glb_to_stl.py "/path/to/folder/with/glb"
  python3 glb_to_stl.py "/path" --recursive --pause 2 --max 10

Output:  <folder>/stl/
"""

from __future__ import annotations

# Defaults (overridden by CLI / prompt)
SOURCE_FOLDER = ""
STL_SUBDIR = "stl"
RECURSIVE = False
PAUSE_BETWEEN_FILES = 1.0
SKIP_EXISTING = True
MAX_FILES = None
BLENDER_BIN = "blender"

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path


def _in_blender() -> bool:
    try:
        import bpy  # noqa: F401

        return True
    except ImportError:
        return False


def _safe_name(name: str) -> str:
    name = re.sub(r"[^\w\-]+", "_", name, flags=re.UNICODE).strip("_")
    return name[:80] or "model"


def _list_glbs(folder: Path, recursive: bool, stl_subdir: str) -> list[Path]:
    if recursive:
        files = list(folder.rglob("*.glb")) + list(folder.rglob("*.GLB"))
    else:
        files = list(folder.glob("*.glb")) + list(folder.glob("*.GLB"))
    stl_dir = (folder / stl_subdir).resolve()
    out: list[Path] = []
    seen: set[Path] = set()
    for p in sorted(files, key=lambda x: str(x).lower()):
        try:
            rp = p.resolve()
            if stl_dir in rp.parents or rp.parent == stl_dir:
                continue
        except OSError:
            rp = p
        if rp not in seen:
            seen.add(rp)
            out.append(p)
    return out


def _clean_path_input(raw: str) -> str:
    raw = raw.strip().strip("'\"")
    if "\\ " in raw:
        raw = raw.replace("\\ ", " ")
    return raw


def _ask_folder(default: str = "") -> Path:
    print()
    print("Folder with .glb files")
    print("  → paste a path, or drag-and-drop the folder here, then Enter")
    if default:
        print(f"  → [Enter alone] uses: {default}")
    print()
    while True:
        try:
            raw = input("Folder path: ")
        except (EOFError, KeyboardInterrupt):
            print("\nCancelled.")
            raise SystemExit(130)

        raw = _clean_path_input(raw)
        if not raw:
            if default:
                raw = default
            else:
                print("  Empty path, try again.")
                continue

        path = Path(raw).expanduser()
        try:
            path = path.resolve()
        except OSError:
            pass

        if not path.exists():
            print(f"  Not found: {path}")
            continue
        if not path.is_dir():
            print(f"  Not a directory: {path}")
            continue
        return path


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="glb_to_stl",
        description="Convert .glb files in a folder to .stl via Blender (one at a time, RAM-friendly).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 glb_to_stl.py
  python3 glb_to_stl.py "~/models"
  python3 glb_to_stl.py "/path/to/glb" --recursive --pause 2
  python3 glb_to_stl.py "/path/to/glb" --max 5 --no-skip

Install Blender:
  Arch/Manjaro:  sudo pacman -S blender
  Ubuntu/Debian: sudo apt install blender
  Windows/macOS: https://www.blender.org/download/
        """,
    )
    p.add_argument(
        "folder",
        nargs="?",
        default=None,
        help="Source folder of .glb files (if omitted: prompt in terminal)",
    )
    p.add_argument(
        "-o",
        "--out-subdir",
        default=STL_SUBDIR,
        help=f"Output subfolder inside the source folder (default: {STL_SUBDIR})",
    )
    p.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        default=RECURSIVE,
        help="Also scan subfolders",
    )
    p.add_argument(
        "--pause",
        type=float,
        default=PAUSE_BETWEEN_FILES,
        help=f"Seconds between files (default: {PAUSE_BETWEEN_FILES})",
    )
    p.add_argument(
        "--max",
        type=int,
        default=MAX_FILES,
        dest="max_files",
        help="Limit number of files (for testing)",
    )
    p.add_argument(
        "--no-skip",
        action="store_true",
        help="Overwrite existing .stl files",
    )
    p.add_argument(
        "--blender",
        default=BLENDER_BIN,
        help=f"Blender binary (default: {BLENDER_BIN})",
    )
    return p.parse_args(argv)


def run_as_launcher(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
        if "--" in argv:
            argv = argv[argv.index("--") + 1 :]

    args = _parse_args(argv)
    script = Path(__file__).resolve()

    if args.folder:
        src = Path(_clean_path_input(args.folder)).expanduser()
        try:
            src = src.resolve()
        except OSError:
            pass
        if not src.is_dir():
            print(f"Folder not found: {src}")
            return 1
    else:
        src = _ask_folder(SOURCE_FOLDER.strip())

    recursive = bool(args.recursive)
    pause = float(args.pause)
    skip_existing = not bool(args.no_skip)
    max_files = args.max_files
    stl_subdir = args.out_subdir or STL_SUBDIR
    blender_bin = args.blender

    glbs = _list_glbs(src, recursive, stl_subdir)
    if max_files is not None:
        glbs = glbs[: int(max_files)]
    if not glbs:
        print(f"No .glb files in {src}")
        return 1

    out = src / stl_subdir
    print()
    print("glb-to-stl")
    print(f"  Source : {src}")
    print(f"  Output : {out}")
    print(f"  Files  : {len(glbs)}")
    print(f"  Pause  : {pause}s between files")
    print(f"  Blender: {blender_bin}")
    print()

    env = os.environ.copy()
    env["GLB2STL_SRC"] = str(src)
    env["GLB2STL_SUBDIR"] = stl_subdir
    env["GLB2STL_RECURSIVE"] = "1" if recursive else "0"
    env["GLB2STL_PAUSE"] = str(pause)
    env["GLB2STL_SKIP"] = "1" if skip_existing else "0"
    env["GLB2STL_MAX"] = "" if max_files is None else str(max_files)

    cmd = [blender_bin, "--background", "--python", str(script)]
    print("→", " ".join(cmd))
    print()
    try:
        proc = subprocess.run(cmd, env=env)
    except FileNotFoundError:
        print(f"Blender not found ({blender_bin}).")
        print("  Arch/Manjaro:  sudo pacman -S blender")
        print("  Ubuntu/Debian: sudo apt install blender")
        print("  Or pass: --blender /path/to/blender")
        return 1
    return int(proc.returncode or 0)


def run_in_blender() -> None:
    import bpy  # type: ignore

    # Prefer new env names; fall back to old MESHY_* if present
    src_raw = (
        os.environ.get("GLB2STL_SRC")
        or os.environ.get("MESHY_GLB_SRC")
        or SOURCE_FOLDER
        or "."
    )
    src = Path(src_raw).expanduser().resolve()
    sub = os.environ.get("GLB2STL_SUBDIR") or os.environ.get("MESHY_STL_SUBDIR") or STL_SUBDIR
    recursive = (os.environ.get("GLB2STL_RECURSIVE") or os.environ.get("MESHY_RECURSIVE") or "0") == "1"
    pause = float(
        os.environ.get("GLB2STL_PAUSE")
        or os.environ.get("MESHY_PAUSE")
        or str(PAUSE_BETWEEN_FILES)
    )
    skip_existing = (os.environ.get("GLB2STL_SKIP") or os.environ.get("MESHY_SKIP_EXISTING") or "1") == "1"
    max_raw = os.environ.get("GLB2STL_MAX") or os.environ.get("MESHY_MAX_FILES") or ""
    max_files = int(max_raw) if max_raw.strip().isdigit() else None

    out_dir = src / sub
    out_dir.mkdir(parents=True, exist_ok=True)

    files = _list_glbs(src, recursive, sub)
    if max_files is not None:
        files = files[:max_files]

    print(f"Blender worker — {len(files)} GLB → {out_dir}")

    ok = skip = fail = 0

    def clear_scene_hard() -> None:
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.delete(use_global=False)
        for collection in (
            bpy.data.meshes,
            bpy.data.materials,
            bpy.data.images,
            bpy.data.textures,
            bpy.data.armatures,
            bpy.data.curves,
            bpy.data.lights,
            bpy.data.cameras,
        ):
            for block in list(collection):
                if getattr(block, "users", 0) == 0:
                    collection.remove(block)
        try:
            bpy.ops.outliner.orphans_purge(
                do_local_ids=True, do_linked_ids=True, do_recursive=True
            )
        except Exception:
            pass

    def export_stl(obj, path: Path) -> None:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        try:
            bpy.ops.wm.stl_export(
                filepath=str(path),
                export_selected_objects=True,
                ascii_format=False,
                apply_modifiers=True,
            )
        except Exception:
            bpy.ops.export_mesh.stl(
                filepath=str(path),
                use_selection=True,
                ascii=False,
                use_mesh_modifiers=True,
            )

    for i, glb in enumerate(files, 1):
        try:
            rel = glb.relative_to(src)
            stem_path = rel.with_suffix("")
        except ValueError:
            stem_path = Path(glb.stem)

        out = out_dir / f"{_safe_name(stem_path.as_posix().replace('/', '_'))}.stl"

        if skip_existing and out.exists() and out.stat().st_size > 0:
            print(f"[{i}/{len(files)}] skip  {out.name}")
            skip += 1
            continue

        try:
            clear_scene_hard()
            before = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=str(glb))
            after = set(bpy.data.objects)
            meshes = [o for o in (after - before) if o.type == "MESH"]
            if not meshes:
                print(f"[{i}/{len(files)}] FAIL {glb.name}: no mesh")
                fail += 1
                continue

            if len(meshes) > 1:
                bpy.ops.object.select_all(action="DESELECT")
                for o in meshes:
                    o.select_set(True)
                bpy.context.view_layer.objects.active = meshes[0]
                bpy.ops.object.join()
                mesh_obj = bpy.context.view_layer.objects.active
            else:
                mesh_obj = meshes[0]

            mesh_obj.name = glb.stem[:60]
            export_stl(mesh_obj, out)
            clear_scene_hard()

            if out.exists() and out.stat().st_size > 0:
                print(f"[{i}/{len(files)}] OK   {out.name} ({out.stat().st_size // 1024} KiB)")
                ok += 1
            else:
                print(f"[{i}/{len(files)}] FAIL {glb.name}: empty export")
                fail += 1
        except Exception as e:
            print(f"[{i}/{len(files)}] FAIL {glb.name}: {e}")
            fail += 1
            try:
                clear_scene_hard()
            except Exception:
                pass

        if pause > 0 and i < len(files):
            time.sleep(pause)

    print("=" * 50)
    print(f"Done — ok={ok}  skip={skip}  fail={fail}")
    print(f"Output: {out_dir}")
    print("=" * 50)


if __name__ == "__main__":
    if _in_blender():
        run_in_blender()
    else:
        raise SystemExit(run_as_launcher())
