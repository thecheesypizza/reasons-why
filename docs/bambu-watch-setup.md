# Bambu X2D Watch Status: Setup Guide

What you get: ntfy alerts on your iPhone and Apple Watch (finished, failed, paused or needs attention,
25/50/75% progress, offline) plus a status page with progress, time left, temperatures, AMS and errors.

## 1. Get the printer details (on the printer's screen)
Open the printer's network settings. You need the **IP address**, the **serial number** and the **LAN access
code**. Keep the printer in its normal cloud mode: you do not need LAN-only mode or Developer Mode, and Bambu
Handy keeps working.

## 2. Install the watcher (Windows PowerShell, in this project folder)
```powershell
py -3 -m venv .venv
.venv\Scripts\pip install -e .
copy config.example.toml config.toml
notepad config.toml
```
Fill in `printer_ip`, `serial`, `access_code`, and a long random `ntfy_topic`. `config.toml` is git-ignored.
Anyone who knows the ntfy topic can read your alerts, so make it long and random.

## 3. Check the connection (do this first)
```powershell
.venv\Scripts\python -m bambuwatch probe
```
Expected: JSON reports from the printer scroll by. If you get a connection or authentication error, stop and
tell Claude: the fallback is reading status through Bambu's cloud feed instead. When it works, press Ctrl-C and
also leave the printer idle for about 5 minutes with `probe` running and note whether reports keep arriving at least every 2 minutes (if they stop, the watcher would send false "offline" alerts, so tell Claude). Save a few reports (with the serial number and access code removed) so the X2D's dual-nozzle fields can be mapped.

## 4. ntfy on your phone
Install the **ntfy** app on the iPhone, subscribe to your topic, and allow notifications. Alerts then mirror to
the Watch automatically while the iPhone is locked and the Watch is on your wrist.

## 5. Run it, and start it at login
```powershell
.venv\Scripts\python -m bambuwatch run          # try it in the foreground first
.\scripts\install-autostart.ps1                  # then register it to start at login
```
The status page is at `http://<PC-address>:8080`. The PC must be on while printing. Allow Python through
Windows Firewall for private networks if asked.

## 6. Reach the page away from home (Tailscale)
Install **Tailscale** on the PC and the iPhone and sign in to the same account. On the PC's MagicDNS name or
Tailscale IP the page is then reachable only from your own devices: `http://<tailscale-name>:8080`.
Do not forward the port on your router.

## 7. Open the page from the Watch
In the iPhone **Shortcuts** app create a shortcut with the action **Open URLs** pointing at the page, or
**Get Contents of URL** on `/api/status` followed by **Show Result**. Turn on **Show on Apple Watch** in the
shortcut's details, then run it from the Watch's Shortcuts app.
