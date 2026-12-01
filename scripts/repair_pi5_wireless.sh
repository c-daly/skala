#!/usr/bin/env bash
# Install Ubuntu's Pi-specific firmware and reload onboard Wi-Fi only.
# Run locally on the Pi with sudo; keep the USB Wi-Fi fallback connected.
set -euo pipefail
[[ $EUID == 0 ]] || { echo 'Run with sudo on the Pi.' >&2; exit 1; }
model=$(tr -d '\0' </proc/device-tree/model)
[[ $model == 'Raspberry Pi 5 '* ]] || { echo 'Requires Raspberry Pi 5.' >&2; exit 1; }
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 ]] || { echo 'Requires Ubuntu 24.04.' >&2; exit 1; }

# Refuse to unload a driver carrying a connected interface.
for net in /sys/class/net/*; do
  driver=$(readlink -f "$net/device/driver" || true)
  if [[ ${driver##*/} == brcmfmac && $(cat "$net/operstate") == up ]]; then
    echo 'Onboard Wi-Fi is already up; refusing to interrupt it.' >&2
    exit 1
  fi
done

apt-get update
apt-get --no-remove install linux-firmware-raspi
modprobe -r brcmfmac
modprobe brcmfmac
sleep 3
ip -brief link
nmcli device status
echo 'Keep USB Wi-Fi connected until an onboard connection has been tested.'
echo 'Bluetooth firmware is installed too; its activation can be checked after a planned reboot.'
