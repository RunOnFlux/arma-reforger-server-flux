"""SteamCMD's depotcache on the install volume.

SteamCMD updates an installed build from that build's depot manifest. When the manifest is not in
its depotcache it asks Steam for it, and Steam refuses an anonymous login every manifest but the
public branch's current one: the update then ends "Error! App '1874900' state is 0x6 after update
job" and the server stays on the old build. The base image keeps the depotcache in the container
layer (HOME=/root, so /root/Steam/depotcache; measured), which is gone whenever Flux re-creates the
container, while the install (/reforger) is on a volume. So the cache is made a link to a folder
on the install volume, and lives as long as the install it describes.
"""
import os
import shutil

INSTALL_DIR = "/reforger"


def default_depotcache():
    # steamcmd.sh of the base image puts SteamCMD's data in ~/Steam (not ~/.local/share/Steam).
    return os.path.join(os.environ.get("FLUX_STEAM_HOME") or os.path.join(os.path.expanduser("~"), "Steam"), "depotcache")


def default_target():
    return os.path.join(os.environ.get("FLUX_INSTALL_DIR") or INSTALL_DIR, "flux-steam", "depotcache")


def link_depotcache(link=None, target=None):
    """Make `link` a symlink to `target`, keeping what `link` already held. Idempotent."""
    link = link or default_depotcache()
    target = target or default_target()
    os.makedirs(target, exist_ok=True)
    if os.path.islink(link):
        if os.readlink(link) == target:
            return
        os.unlink(link)
    elif os.path.isdir(link):
        shutil.copytree(link, target, symlinks=True, dirs_exist_ok=True)
        shutil.rmtree(link)
    elif os.path.lexists(link):
        os.unlink(link)
    os.makedirs(os.path.dirname(link), exist_ok=True)
    os.symlink(target, link)
