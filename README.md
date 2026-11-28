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
