# Pocknix Custom Power

Decky Loader plugin for the **Retroid Pocket 5 running Pocknix**. Live CPU and GPU frequency limits for the `Custom` power profile, with separate settings per game.

- Works only while the `Custom` profile is active.
- Runs as root (needed to write to `/sys`).
- "Restore Custom profile" adds the profile back to `/usr/share/pocknix/power-profiles.conf`.
- Low voltage tables and untested frequencies can freeze games.

## Install
Download `rp5-custom-power.zip` from Releases. In Decky Loader enable Developer mode, then Developer → Install Plugin from ZIP File.

## Build
    npm install && npm run build

The plugin zip contains `main.py`, `plugin.json`, `package.json`, `LICENSE` and `dist/index.js` inside a `rp5-custom-power/` folder.

License: GPL-3.0-or-later.
