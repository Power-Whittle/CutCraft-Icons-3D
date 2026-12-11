# 3D Icons

An icon theme add-on for PowerWhittle. It swaps the built-in flat toolbar and menu icons for soft 3D ones, in two sets:

- **3D**: face-on icons.
- **3D (angled)**: the same icons in a three-quarter view.

Measurement diagrams, tips pictures and the shape-size icons keep the built-in flat look, so their arrows and labels stay easy to read. Any icon a set doesn't include falls back to the built-in one.

## Install

1. In PowerWhittle, open **Gadgets ▸ Add-ons** and install **3D Icons**.
2. Open **Edit ▸ Options ▸ Icons** and pick **3D** or **3D (angled)**.

Releases are signed by the PowerWhittle repository's add-on signing workflow, and PowerWhittle checks the signature when it installs the add-on.

## Layout

- `addon.toml`: the add-on manifest (`kind = "icons"`, one `[[icon_sets]]` entry per set).
- `3d/` and `3d-angled/`: the icons, laid out like the app's `assets/icons/` folder. A picture replaces the built-in icon at the same path.
- `scripts/`: the Python scripts that made the icons, with their tests. They are not part of the add-on download.

## Icon scripts

The scripts need Python 3 with Pillow and NumPy, and these settings:

- `VERTEX_PROJECT`: your Google Cloud project, for the scripts that use Vertex AI (`_agy-test/` and `view-cube/`).
- `PW_REPO`: a PowerWhittle checkout, for the app's original icons.

They read and write working pictures beside themselves in `scripts/`. Those pictures (about 1 GB) are not in this repository, so the tests that compare pictures fail without them. With `wood-3d/`, `wood-3d-straight-clean/`, `_3d-flat-forward/` and `3d-icons/` in place, run this from `scripts/`:

```
PW_REPO=/path/to/PowerWhittle python3 -m unittest discover -s tests
```
