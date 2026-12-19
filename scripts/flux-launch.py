#!/usr/bin/env python3
"""The base image's launcher, with flux-settings.json merged into the config it writes.

Patches launch_config.build_config before /app/launch.py imports it, then runs the launcher as
__main__, so its install step, config generation, mod pruning and signal handling are all the
base image's own.
"""
import os
import runpy
import sys

sys.path.insert(0, "/app")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import launch_config  # noqa: E402  (the base image's module)
import flux_settings  # noqa: E402
import flux_steam  # noqa: E402

_build_config = launch_config.build_config


def build_config(env, base_config):
    config = _build_config(env, base_config)
    try:
        return flux_settings.apply_file(config, env.get("FLUX_SETTINGS_FILE"), log=lambda m: print(m, flush=True))
    except Exception as err:  # never keep a server down over the optional file
        print(f"flux-settings: skipped ({err})", flush=True)
        return config


launch_config.build_config = build_config

# Before the launcher's SteamCMD runs: its depotcache goes on the install volume (see flux_steam.py).
try:
    flux_steam.link_depotcache()
except Exception as err:  # the update still works for a build whose manifest Steam hands out
    print(f"flux: could not keep SteamCMD's depotcache on the install volume ({err})", flush=True)

if os.environ.get("ARMA_CONFIG", "docker_generated") != "docker_generated":
    print("flux-settings: ARMA_CONFIG names a config file, so flux-settings.json is not used", flush=True)

sys.argv = ["/app/launch.py"]
runpy.run_path("/app/launch.py", run_name="__main__")
