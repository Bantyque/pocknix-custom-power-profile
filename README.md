# Pocknix Custom Power

Decky Loader plugin for the **Pocknix**. Live CPU and GPU frequency limits for the `Custom` power profile, with separate settings per game.

- Works only while the `Custom` profile is active.
- Runs as root (needed to write to `/sys`).
- "Restore Custom profile" adds the profile back to `/usr/share/pocknix/power-profiles.conf`.
- Low voltage tables and untested frequencies can freeze games.

Tested on Retroid Pocket 5

## Install
Create `custom` power-profile.
```
f=/usr/share/pocknix/power-profiles.conf
sudo cp \$f ~/power-profiles.conf.orig
printf '\n[profile.Custom]\nlabel = Custom\nunderclock = none\ncpu_max = 1.0\ngpu_min = 0.63\ngpu_max = 0.73\n' | sudo tee -a \$f
sudo systemctl restart pocknix-perfd
```
    
Download `custom-power.zip` from Releases. In Decky Loader enable Developer mode, then Developer → Install Plugin from ZIP File.

## Build
    npm install && npm run build

The plugin zip contains `main.py`, `plugin.json`, `package.json`, `LICENSE` and `dist/index.js` inside a `rp5-custom-power/` folder.

License: GPL-3.0-or-later.
