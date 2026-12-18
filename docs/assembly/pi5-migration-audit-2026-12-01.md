# Pi 4 SD-card migration to Pi 5: audit

Audit date: 2026-12-01. The original SD card now boots a Raspberry Pi 5 Model B Rev 1.1. Camera, WM8960 HAT, LiDAR and OpenCR are disconnected from the Pi. USB wireless, keyboard and mouse are present. This is a compute-platform audit, not a peripheral qualification or powered robot test.

## Results and actions

| Area | Observed evidence | Action/status |
| --- | --- | --- |
| OS/kernel | Ubuntu 24.04.5 arm64; running `6.8.0-1068-raspi`; matching `linux-raspi`, image and header metapackages installed; `dpkg --audit` empty | Retain Noble/Jazzy. Package currency still needs a privileged APT refresh; running successfully does not prove every peripheral works. |
| Onboard Wi-Fi | SDIO chip detected, `brcmfmac` loaded, but no onboard network interface. Boot log reports missing Pi 5 firmware and NVRAM files, followed by an HT clock timeout | Install `linux-firmware-raspi`, then reload onboard Wi-Fi and test association. Repair script staged; installation not yet verified. |
| Bluetooth | `hci0` exists and service runs, but boot log reports missing BCM4345C0 firmware | The same Pi firmware package supplies the missing files. Test after a planned reboot; service status alone is not radio qualification. |
| USB fallback | Ralink RT5370 using `rt2800usb`, interface `wlx000f60083c18`, carrying SSH | Preserve until onboard Wi-Fi has a tested connection and SSH route. |
| Camera software | Existing standalone launcher forces a custom libcamera 0.8 build containing only `ipa_rpi_vc4.so`; installed `ros-jazzy-libcamera` also supplies PiSP | Replaced standalone launcher with model-aware `scripts/skala-camera`; Pi 5 selects `/opt/ros/jazzy`, including its IPA module, configuration and proxy paths. Original launcher backed up. |
| Camera hardware | Kernel PiSP/CFE devices present; IMX708 probe fails with sensor disconnected | Expected absence. Launcher smoke test reaches libcamera 0.8 and exits with `no cameras available`. No image-capture pass. Use a Pi 5-compatible 22-pin-to-15-pin camera cable and verify CAM connector/overlay selection before testing. |
| Audio | HAT disconnected; WM8960 I2C reset fails; sound-card deferred probe reports a parse error; only HDMI ALSA devices appear | No audio hardware fault inferred. Retain custom overlay pending attached-HAT test and Pi 5 clock/DAI validation. |
| Audio overlay | `skala-wm8960.dtbo` uses simple-audio-card, fixed 12.288 MHz clock, `i2c1` and `i2s`; live `i2s` resolves to RP1 clock-producer node | Presence of an alias does not prove a working audio link. Legacy vendor DKMS entry is only `added`, and vendor service remains enabled. Review against the active in-kernel route before enabling/reinstalling vendor drivers. |
| Boot config | KMS entries reside under different model filters (`all`, `pi3+`, `pi02`); `imx708` is explicit and camera autodetection is disabled | KMS lines are not duplicate active Pi 5 overlays. Leave intact. Keep explicit camera/audio configuration pending physical tests. |
| GPIO/I2C/SPI | GPIO chip nodes, I2C and SPI nodes exist; Pi 5 RP1 aliases resolve | Enumeration only. Do not assume Pi 4 gpiochip numbering or old board-specific libraries. No pin-drive tests performed. |
| EEPROM | Running 2025-06-13 release; local default-channel updater offers 2025-12-08 | Update available, not installed by this audit. Reassess after package refresh; schedule with stable power and planned reboot. |
| Power/thermal | `get_throttled=0x0`; temperature approximately 48 C during light use | No reported power/throttle flags in this session. Final supply, cooling, USB power budget and sustained-load performance remain unqualified. No fan RPM interface observed. |
| ROS/Foxglove | Jazzy installed; user Foxglove service active on localhost:8765; ROS domain 31/local discovery configuration retained; NTP synchronized | Preserve. No physical sensor publishers running because peripherals are disconnected. |
| Storage/desktop | Root filesystem about 80% used, 5.6 GB free; boot partition 315 MB free. Desktop Tracker index service has SQL errors; journal reports an unclean shutdown | Keep free space for updates. Tracker is a desktop indexing issue, not evidence of ROS failure. No card-corruption diagnosis and no index deletion performed. |
| Package administration | APT source files mode 0600; unprivileged APT queries cannot read them; passwordless sudo unavailable | Do not infer missing repositories from unprivileged queries. Privileged package actions require local authentication. No blanket permission changes. |

## Installed camera correction

Repository source: `scripts/skala-camera`. Installed standalone path on the Pi: `~/.local/bin/skala-camera`. Backup: `~/.local/bin/skala-camera.before-pi5-20261201`.

At the initial audit, Pi 5 used the packaged library and PiSP IPA. The hardware-disconnected smoke test reached libcamera and reported `no cameras available`.

Later on December 1, the IMX708 registered on CAM/DISP 0 with `dtoverlay=imx708,cam0`. The packaged libcamera expected different PiSP media-entity names from those exposed by `6.8.0-1068-raspi`. A user-local build of the [Raspberry Pi libcamera fork](https://github.com/raspberrypi/libcamera/tree/2b43d826466cb5c07229be546d0743a786a776f5) (`upstream/0.8.0+rpt20261104`) matched the kernel. It was built in release mode with `rpi/pisp` for pipelines and IPAs, using Jazzy's libpisp 1.5.0 with a corrected local pkg-config include path that adds `/opt/ros/jazzy/include`. Udev enumeration and optional apps, tests, documentation, GStreamer and Python bindings were disabled for the trial build.

The deployed launcher now prefers `~/.local/share/skala-libcamera-pi5` on Pi 5, then falls back to the packaged PiSP library. Pi 4 retains its existing path selection. The previous launcher is backed up as `~/.local/bin/skala-camera.before-local-pisp-20261201`. Three ROS image messages arrived with advancing timestamps, an 800 × 600 JPEG decoded, and the deployed launcher published JPEG data again. The camera calibration file is still absent.

## WM8960 capture follow-up

With the HAT fitted, ALSA listed `wm8960soundcard` as a capture device on the Pi 5 RP1 I²S interface. A five-second capture using `hw:CARD=wm8960soundcard,DEV=0` at 16 kHz, stereo, `S32_LE` contained signal on both channels. The on-demand ROS publisher also delivered a decoded 20 ms stereo PCM block through the Pi's Foxglove WebSocket. Capture stopped after the check. Speaker playback and simultaneous sensor load were outside this check.

At audit time, the Pi checkout contained newer commits and uncommitted commissioning tools than the workstation checkout. The audit preserved that checkout and backed up the standalone launcher before replacement. The subsequent December 1 check-in reconciles both histories while retaining the tested post-damage UART firmware as the current application and preserving the earlier USB commissioning evidence.

## Wireless repair handoff

Source: `scripts/repair_pi5_wireless.sh`. Staged on the Pi as `~/repair-skala-pi5-wireless.sh`.

```bash
sudo bash ~/repair-skala-pi5-wireless.sh
```

The script checks Pi 5/Noble, refuses to unload an already-up onboard Wi-Fi interface, refreshes APT and installs `linux-firmware-raspi` with package removals prohibited. It reloads only `brcmfmac`; the current USB adapter uses another driver. It does not reboot, alter network profiles, replace the kernel, change ROS, or flash EEPROM. Shell syntax validation passed; privileged installation remains pending.

After installation, confirm onboard interface creation and driver logs, associate it using a suitable saved network profile, and verify SSH through its address before unplugging the USB adapter. Recheck Bluetooth firmware loading at the next planned reboot.

## Remaining migration checks

1. Complete wireless installation and establish an onboard Wi-Fi connection.
2. Review available supported package updates with privileged APT; retain the installed distribution and avoid a blanket upgrade without checking the transaction.
3. Schedule EEPROM update/reboot, then verify SSH, onboard Wi-Fi, Bluetooth and Foxglove restart.
4. With power off, attach Camera Module 3 using the correct cable; enumerate and save a real frame through the corrected launcher.
5. Attach WM8960, inspect ALSA/driver/DAI state and test recording/playback. Resolve custom-overlay clocking or legacy-service conflicts based on that evidence.
6. Reconnect LiDAR and use its persistent USB identifier. Qualify concurrent sensor capture.
7. Integrate the recovered OpenCR UART adapter on the Pi using a persistent device identifier. Its current bench protocol is not a complete drive controller. Motor tests remain deferred.
8. Update physical packaging for Pi 5 connectors/cooling and the secured UART harness. Remove the Wi-Fi dongle allowance only after onboard wireless is validated.

## Primary references

- [Ubuntu Noble Pi firmware package contents](https://packages.ubuntu.com/noble-updates/arm64/linux-firmware-raspi/filelist)
- [Raspberry Pi camera connector documentation](https://www.raspberrypi.com/documentation/accessories/camera.html)
- [Raspberry Pi boot configuration documentation](https://www.raspberrypi.com/documentation/computers/config_txt.html)
- [Waveshare WM8960 driver source](https://github.com/waveshareteam/WM8960-Audio-HAT)

Runtime findings above come from the Pi's actual configuration, package files, device nodes, logs and source, rather than assuming the older Pi 4 qualification transfers to Pi 5.
