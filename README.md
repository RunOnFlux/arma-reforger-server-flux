# arma-reforger-server-flux

`runonflux/arma-reforger-server-flux`: the Arma Reforger dedicated server for [Flux](https://runonflux.com/games).

It is the ACE team's image ([`ghcr.io/acemod/arma-reforger`](https://github.com/acemod/docker-reforger)) with
two things added on top and nothing taken away. Everything the base image does (SteamCMD install and
update on every start, the config written from `GAME_*`, `SERVER_*`, `RCON_*`, `PERSISTENCE_*`,
`OPERATING_*` variables, Workshop mods, `GAME_MODS_AUTO_PRUNE`) works as documented there.

## Why an image of our own

FluxOS allows **20 environment variables per component**. The marketplace spec plus the passwords
already use 19, so the settings a server owner wants beyond that (hide the server from the browser,
BattlEye, voice chat, AI limit, join queue, save retention, RCON limits) cannot travel as variables, and
the base image has no other way in: `ARMA_CONFIG=<file>` replaces the generated config entirely, which
would drop the ports, passwords and mods the environment owns.

## What it adds

### `flux-settings.json`

`/home/profile/flux-settings.json` (the synced data volume) is merged over the generated config on every
start. The Flux panel's Settings tab writes it; a restart is all that applies a change (no spec update).

Only the keys in `scripts/flux_settings.py` `SCHEMA` are applied: `game.visible`, `game.gameProperties.*`
(BattlEye, fast validation, grass and network view distance, the three VON switches, persistence save
retention/keep/load), `operating.*` (AI limit, player save time, slot reservation, join queue size, lobby
sync, disable server shutdown) and `rcon.permission|maxClients` (the game ignores RCON whitelist and blacklist arrays, measured, so they are not offered). An unknown key, a
wrong type or a value out of range is dropped and logged on its own line; the rest still applies. A
missing, unreadable or non-object file changes nothing. Ports, addresses, passwords, mods and the
scenario are never taken from the file.

### `FLUX_RESTART_TIME`

`HH:MM` (24 hour, in `TZ`), empty = no scheduled restart. At that time the supervisor sends the launcher
the same SIGTERM as a stop (the server saves and exits), then starts it again, which is also when
SteamCMD updates the game. A launcher that dies on its own ends the container with its exit code, as in
the base image. The game has no broadcast command, so players are not warned in chat.

### SteamCMD's depotcache on the install volume

SteamCMD updates an installed build from that build's depot manifest, and Steam refuses an anonymous login every manifest but the public branch's current one. The base image keeps SteamCMD's depotcache in the container layer, so a re-created container lost it and an update could end `state is 0x6`. `~/Steam/depotcache` is now a link to `/reforger/flux-steam/depotcache`, beside the install (existing manifests are kept).

### Defaults

`ARMA_MAX_FPS=60`, `ARMA_PARAMS=-loadSessionSave` and `PERSISTENCE_AUTO_SAVE_INTERVAL=10` are image
defaults, so a spec does not spend three of its 20 variables on them.

## Development

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
docker build -t arma-reforger-server-flux:local .
./tests/test-image.sh        # the real launcher and supervisor around a stand-in server
```

A change to what the image does bumps `VERSION` and gets a line below.

## Versions

- **1.0.0**: `flux-settings.json`, `FLUX_RESTART_TIME`, image defaults.
- **1.0.1** (2026-12-19): game updates after a re-created container: SteamCMD's depotcache (`/root/Steam/depotcache`, used by the base image's launcher) is kept on the install volume (`/reforger/flux-steam/depotcache`). Link only: the update loop is the base image's.
