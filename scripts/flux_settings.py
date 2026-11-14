"""flux-settings.json: the settings the hub's panel edits, merged over the generated config.

The base image writes /reforger/Configs/docker_generated.json from its environment on EVERY start.
This module takes one more JSON file from the data volume and merges the keys it knows over that
config, so a setting needs no environment variable (FluxOS allows 20 per component) and changing
one needs no spec update, only a restart.

Rules that keep a bad file from keeping the server down:
  * a missing file is no change; an unreadable or non-object file is ignored and logged;
  * only the keys in SCHEMA are applied. An unknown key, a wrong type or a value out of range is
    dropped (and logged) on its own, the rest of the file still applies;
  * the ports, addresses, passwords, mods and scenario are never taken from the file: they belong to
    the environment and the Mods tab.

Pure functions, no I/O except `load` and `apply_file`; tests/test_settings.py runs them.
"""
import json
import os

DEFAULT_PATH = "/home/profile/flux-settings.json"

# Ranges for grass/network view distance, save retention, slot reservation, join queue and RCON
# clients are the GAME'S OWN: its JSON schema check refuses anything else at boot ("Server Config file
# is Invalid"), measured on build 1.9.0.37 with a real boot. aiLimit and playerSaveTime have no schema
# range in the game; theirs here are ours. rcon.whitelist/blacklist are NOT here on purpose: the game logs
# "JsonApi Array name=whitelist found in JSON - which missing adequate script declaration, items will be
# skipped" and a blacklisted address still logged in (1.9.0.37, real boot), so they do nothing.
# path -> (kind, minimum, maximum). kind: bool, int (minimum/maximum inclusive), enum (minimum is the
# tuple of allowed values), cidr-list (a list of strings, at most 64, each 1..64 characters).
SCHEMA = {
    ("game", "visible"): ("bool",),
    ("game", "gameProperties", "battlEye"): ("bool",),
    ("game", "gameProperties", "fastValidation"): ("bool",),
    ("game", "gameProperties", "serverMinGrassDistance"): ("int", 50, 150),
    ("game", "gameProperties", "networkViewDistance"): ("int", 500, 5000),
    ("game", "gameProperties", "VONDisableUI"): ("bool",),
    ("game", "gameProperties", "VONDisableDirectSpeechUI"): ("bool",),
    ("game", "gameProperties", "VONCanTransmitCrossFaction"): ("bool",),
    ("game", "gameProperties", "persistence", "saveRetention"): ("int", 1, 128),
    ("game", "gameProperties", "persistence", "keepSessionSave"): ("bool",),
    ("game", "gameProperties", "persistence", "loadSessionSave"): ("bool",),
    ("operating", "aiLimit"): ("int", -1, 100000),
    ("operating", "playerSaveTime"): ("int", 5, 3600),
    ("operating", "slotReservationTimeout"): ("int", 5, 300),
    ("operating", "disableServerShutdown"): ("bool",),
    ("operating", "lobbyPlayerSynchronise"): ("bool",),
    ("operating", "joinQueue", "maxSize"): ("int", 0, 50),
    ("rcon", "permission"): ("enum", ("admin", "monitor")),
    ("rcon", "maxClients"): ("int", 1, 16),
}


def _valid(spec, value):
    kind = spec[0]
    if kind == "bool":
        return isinstance(value, bool)
    if kind == "int":
        return isinstance(value, int) and not isinstance(value, bool) and spec[1] <= value <= spec[2]
    if kind == "enum":
        return isinstance(value, str) and value in spec[1]
    if kind == "list":
        return (
            isinstance(value, list)
            and len(value) <= 64
            and all(isinstance(v, str) and 0 < len(v) <= 64 and v == v.strip() for v in value)
        )
    return False


def _flatten(node, prefix=()):
    """Every leaf of a nested dict as (path, value); a list is a leaf."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _flatten(value, prefix + (key,))
    else:
        yield prefix, node


def clean(raw, log=print):
    """The part of `raw` that the schema accepts, as a list of (path, value)."""
    accepted = []
    for path, value in _flatten(raw):
        spec = SCHEMA.get(path)
        name = ".".join(str(p) for p in path)
        if spec is None:
            log(f"flux-settings: ignoring {name}: not a setting this image takes")
        elif not _valid(spec, value):
            log(f"flux-settings: ignoring {name}={json.dumps(value)}: not a valid value")
        else:
            accepted.append((path, value))
    return accepted


def apply(config, raw, log=print):
    """`config` with the accepted settings of `raw` merged in. Returns (config, applied paths)."""
    accepted = clean(raw, log)
    applied = []
    for path, value in accepted:
        if path[0] == "rcon" and not isinstance(config.get("rcon"), dict):
            # No RCON password, no RCON block: nothing to tune.
            log(f"flux-settings: ignoring {'.'.join(path)}: RCON is not enabled on this server")
            continue
        node = config
        for key in path[:-1]:
            child = node.get(key)
            if not isinstance(child, dict):
                child = {}
                node[key] = child
            node = child
        node[path[-1]] = value
        applied.append(".".join(path))
    return config, applied


def load(path, log=print):
    """The parsed file, or None when there is nothing usable (missing is silent)."""
    try:
        with open(path, encoding="utf-8-sig") as handle:
            raw = json.load(handle)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as err:
        log(f"flux-settings: {path} is not readable JSON ({err}); ignoring it")
        return None
    if not isinstance(raw, dict):
        log(f"flux-settings: {path} must hold a JSON object; ignoring it")
        return None
    return raw


def apply_file(config, path=None, log=print):
    path = path or os.environ.get("FLUX_SETTINGS_FILE") or DEFAULT_PATH
    raw = load(path, log)
    if raw is None:
        return config
    config, applied = apply(config, raw, log)
    if applied:
        log(f"flux-settings: applied {', '.join(applied)} from {path}")
    return config
