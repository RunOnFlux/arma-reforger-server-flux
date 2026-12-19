#!/bin/bash
# Runs INSIDE the built image (see ../test-image.sh).
set -uo pipefail

pass=0
fail=0
check() { # description, expected, actual
  if [ "$2" = "$3" ]; then
    pass=$((pass + 1))
  else
    fail=$((fail + 1))
    printf 'FAIL %s\n  expected: [%s]\n  actual:   [%s]\n' "$1" "$2" "$3"
  fi
}

# A stand-in server: logs its start, saves for a second on SIGINT (as the real one does on a stop).
cat >/fake-server.sh <<'EOS'
#!/bin/bash
echo "fake-server up"
trap 'echo "fake-server saving"; sleep 1; echo "fake-server saved"; exit 0' INT
while true; do sleep 0.3; done
EOS
chmod +x /fake-server.sh
mkdir -p /home/profile

export SKIP_INSTALL=true ARMA_BINARY=/fake-server.sh RCON_PASSWORD=abcdefgh1 GAME_PASSWORD_ADMIN=adminpass1 TZ=UTC

# --- the image's own defaults ------------------------------------------------------------------
check "ARMA_MAX_FPS default" "60" "${ARMA_MAX_FPS}"
check "ARMA_PARAMS default" "-loadSessionSave" "${ARMA_PARAMS}"
check "autosave default" "10" "${PERSISTENCE_AUTO_SAVE_INTERVAL}"
check "no scheduled restart by default" "" "${FLUX_RESTART_TIME-unset}"

# --- flux-settings.json reaches the generated config --------------------------------------------
cat >/home/profile/flux-settings.json <<'EOJ'
{"game":{"visible":false,"gameProperties":{"VONDisableUI":true,"networkViewDistance":99999}},"operating":{"aiLimit":80,"joinQueue":{"maxSize":10}},"rcon":{"maxClients":3},"bindPort":1}
EOJ
python3 /opt/flux/flux-run.py >/tmp/run.log 2>&1 &
sup=$!
sleep 8
kill -TERM "${sup}"
wait "${sup}"
cfg=/reforger/Configs/docker_generated.json
get() { python3 -c "import json,sys; d=json.load(open('$cfg')); print(eval(sys.argv[1]))" "$1"; }
check "visible off" "False" "$(get 'd["game"]["visible"]')"
check "VON UI off" "True" "$(get 'd["game"]["gameProperties"]["VONDisableUI"]')"
check "out-of-range view distance refused" "1000" "$(get 'd["game"]["gameProperties"]["networkViewDistance"]')"
check "AI limit" "80" "$(get 'd["operating"]["aiLimit"]')"
check "join queue" "10" "$(get 'd["operating"]["joinQueue"]["maxSize"]')"
check "rcon clients" "3" "$(get 'd["rcon"]["maxClients"]')"
check "bind port untouched" "2001" "$(get 'd["bindPort"]')"
check "persistence autosave from the image default" "10" "$(get 'd["game"]["gameProperties"]["persistence"]["autoSaveInterval"]')"
check "depotcache is linked to the install volume" "/reforger/flux-steam/depotcache" "$(readlink "${HOME}/Steam/depotcache")"
check "banner printed" "1" "$(grep -c 'server image by FluxCloud' /tmp/run.log)"
check "a stop is forwarded and saves first" "1" "$(grep -c 'fake-server saved' /tmp/run.log)"

# --- a broken file never keeps the server down ----------------------------------------------------
echo '{broken' >/home/profile/flux-settings.json
python3 /opt/flux/flux-run.py >/tmp/run2.log 2>&1 &
sup=$!
sleep 6
kill -TERM "${sup}"
wait "${sup}"
check "broken file ignored, server started" "1" "$(grep -c 'fake-server up' /tmp/run2.log)"
check "broken file reported" "1" "$(grep -c 'not readable JSON' /tmp/run2.log)"

# --- a second stop signal while the server is saving does not kill it -----------------------------
python3 /opt/flux/flux-run.py >/tmp/run4.log 2>&1 &
sup=$!
sleep 6
kill -TERM "${sup}"; sleep 0.3; kill -TERM "${sup}"
wait "${sup}"; code=$?
check "two stop signals: still saved" "1" "$(grep -c 'fake-server saved' /tmp/run4.log)"
check "two stop signals: clean exit" "0" "${code}"

# --- the scheduled restart --------------------------------------------------------------------------
rm -f /home/profile/flux-settings.json
now_m="$(date -u +%-M)"; now_h="$(date -u +%-H)"
target="$(printf '%02d:%02d' "${now_h}" $(((now_m + 1) % 60)))"
[ $(((now_m + 1) / 60)) -gt 0 ] && target="$(printf '%02d:00' $(((now_h + 1) % 24)))"
FLUX_RESTART_TIME="${target}" python3 /opt/flux/flux-run.py >/tmp/run3.log 2>&1 &
sup=$!
sleep 100
kill -TERM "${sup}"
wait "${sup}"
check "scheduled restart stopped the server" "1" "$(grep -c 'scheduled restart: stopping the server' /tmp/run3.log)"
check "...and started the next one" "2" "$(grep -c 'fake-server up' /tmp/run3.log)"

printf '%s passed, %s failed\n' "${pass}" "${fail}"
[ "${fail}" -eq 0 ]
