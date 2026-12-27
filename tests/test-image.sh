#!/usr/bin/env bash
# Verify a local image offline, using a disposable desktop home.
set -euo pipefail

image=${1:?Usage: test-image.sh LOCAL_IMAGE}
engine=${CONTAINER_ENGINE:-docker}
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
version=$(sed -n 's/^ARG OMARCHY_VERSION=//p' "$repo/Containerfile")
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
label=$("$engine" image inspect --format '{{ index .Config.Labels "org.opencontainers.image.version" }}' "$image")
[[ $label == "$version" ]]

"$engine" run --rm --pull=never --network=none --user abc --entrypoint /bin/bash \
  -e HOME=/tmp/webtop-test -i "$image" -s -- "$version" <<'CHECK'
set -euo pipefail
for package in omarchy omarchy-settings; do
  installed=$(pacman -Q "$package")
  echo "$installed"
  [[ ${installed%-*} == "$package $1" ]]
  grep -Fxq "$installed" /usr/share/webtop/installed-packages.txt
done
pacman -Q hyprland quickshell owe folio omaview omacut flowtunes
[[ $(cat /defaults/omarchy-profile.version) == "$(pacman -Q omarchy)" ]]
mkdir -p "$HOME"
if ! omarchy-init-home; then
  tail -n 40 "$HOME/.local/state/omarchy/logs/profile-init.log"
  exit 1
fi
cmp /defaults/omarchy-profile.version "$HOME/.local/state/omarchy/done/container-profile-v1"
omarchy-cmd-default-browser
echo '-- personal setting' >> "$HOME/.config/hypr/monitors.lua"
omarchy-init-home
grep -Fxq -- '-- personal setting' "$HOME/.config/hypr/monitors.lua"
echo 'ok - packaged release, fresh desktop profile, default browser and preserved settings'
CHECK
