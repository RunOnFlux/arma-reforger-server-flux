# CLAUDE.md

A **Docker image repo**, not an application: `runonflux/arma-reforger-server-flux`, a thin layer over
`ghcr.io/acemod/arma-reforger` (see README.md for why). Same family as `~/work/7dtd-server-flux` and
`~/work/zomboid-server-flux`.

## Commands

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
docker build -t arma-reforger-server-flux:local .
./tests/test-image.sh
docker run --rm -v "$PWD:/mnt" -w /mnt koalaman/shellcheck:stable -x tests/*.sh tests/image/*.sh .github/ci/*.sh
```

## The files

- `scripts/flux-run.py`: PID 1. Banner, runs the launcher, forwards a stop, restarts on schedule.
- `scripts/flux-launch.py`: patches `launch_config.build_config` (the base image's own module in
  `/app`) so `flux_settings.apply_file` runs on the generated config, then runs `/app/launch.py` as
  `__main__`. Everything else is the base image's.
- `scripts/flux_settings.py`: the SCHEMA and the merge. **The hub's panel has the same list** (the
  Settings tab in games-website `src/games/arma-reforger/`): change both together.
- `scripts/flux_steam.py`: links SteamCMD's depotcache (`~/Steam/depotcache` in the base image) to
  `/reforger/flux-steam/depotcache` on the install volume, run by `flux-launch.py` before the base launcher's
  SteamCMD. Steam refuses an anonymous login every depot manifest but the public one's, so an update from an
  installed build needs that build's manifest kept, or it ends "state is 0x6". The base's update (`app_update
  ... validate`, in `/app/launch.py`) is not ours to change: no 0x6 fallback here.
- `scripts/flux_schedule.py`: `FLUX_RESTART_TIME` parsing.

## Things that will bite you

- **The base image's launcher is imported, not copied.** If ACE renames `build_config` or moves
  `launch_config`, `flux-launch.py` fails at start: `tests/test-image.sh` catches it before a publish.
- **The image test uses a stand-in server**, not the game. A new setting still needs one real boot
  (the game refuses a config it does not like: "Server Config file is Invalid").
- **Flux stops a container with Docker's default 10 seconds.** Nothing is added to the stop path.
- **Publishing `:latest` restarts every server on it** (FluxOS checks tags every six hours).
