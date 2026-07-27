# glb-to-stl

Batch-convert **`.glb` → `.stl`** with [Blender](https://www.blender.org/), one file at a time so RAM stays under control.

Standalone tool — no Meshy, no project deps. Only **Python 3.10+** and **Blender** on the machine.

## Why

AI / web 3D tools often export **GLB**. Slicers (Orca, Prusa, Bambu, Creality…) prefer **STL**.  
This script imports each GLB in Blender, exports binary STL, purges the scene, then moves on.

## Requirements

| | |
|--|--|
| Python | 3.10+ (stdlib only) |
| Blender | 3.x – 5.x on `PATH`, or pass `--blender` |

```bash
# Arch / Manjaro
sudo pacman -S blender

# Ubuntu / Debian
sudo apt install blender
```

## Install (any PC)

```bash
git clone git@github.com:ledutheo/glb-to-stl.git
cd glb-to-stl
chmod +x glb_to_stl.py

# optional: put on PATH
mkdir -p ~/.local/bin
ln -sf "$(pwd)/glb_to_stl.py" ~/.local/bin/glb-to-stl
```

## Usage

```bash
# Interactive: asks for the folder (drag & drop works)
python3 glb_to_stl.py

# Path as argument
python3 glb_to_stl.py "/path/to/folder/with/glb"

# Options
python3 glb_to_stl.py "/path" --recursive --pause 2 --max 10
python3 glb_to_stl.py "/path" --no-skip --out-subdir mes_stl
python3 glb_to_stl.py "/path" --blender /usr/bin/blender
```

**Output:** `<your_folder>/stl/*.stl`  
Existing non-empty STL files are skipped (use `--no-skip` to overwrite).

### Options

| Flag | Meaning |
|------|---------|
| `folder` | Source directory (optional → prompt) |
| `-o` / `--out-subdir` | Subfolder name inside source (default `stl`) |
| `-r` / `--recursive` | Scan subfolders |
| `--pause N` | Seconds between files (default `1.0`) |
| `--max N` | Only convert N files (test) |
| `--no-skip` | Overwrite existing STL |
| `--blender PATH` | Blender binary |

## How it works

1. Launcher (`python3 glb_to_stl.py`) lists `.glb` files.
2. Starts `blender --background --python glb_to_stl.py` with env config.
3. Worker: for each file → import glTF → join meshes if needed → export STL → purge RAM.
4. Optional pause between files.

Compatible with **Blender 5** (`wm.stl_export`) and older (`export_mesh.stl` fallback).

## Notes

- Textures in GLB are ignored for STL (mesh only) — expected.
- High-poly / 4K-textured GLB can produce large STL (tens of MB each).
- Not a repair tool: bad geometry stays bad; use Blender/MeshLab if needed.

## License

MIT — see [LICENSE](LICENSE).
