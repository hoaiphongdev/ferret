<div align="center">

<img src="docs/hero.svg" alt="ferret: iPhone storage, from your terminal" width="100%">

<br>

[![macOS](https://img.shields.io/badge/macOS-only-1a1b26?style=for-the-badge&logo=apple&logoColor=c0caf5)](#requirements)
[![Python](https://img.shields.io/badge/python-3.11%2B-7aa2f7?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org)
[![Textual](https://img.shields.io/badge/TUI-Textual-bb9af7?style=for-the-badge)](https://textual.textualize.io)
[![License: MIT](https://img.shields.io/badge/license-MIT-9ece6a?style=for-the-badge)](LICENSE)

**English** · [Tiếng Việt](README.vi.md)

</div>

---

Your iPhone keeps filling up with **System Data**, and Settings gives you no button to fix it.
**ferret** plugs into the phone from your Mac and shows, in a fast, good-looking terminal dashboard,
where the space actually goes. Then it cleans what can be cleaned and walks you through the one fix
that really clears bloated System Data. Every step is **dry-run first** and shows **before → after in GB and %**.

```bash
curl -fsSL https://raw.githubusercontent.com/hoaiphongdev/ferret/main/install.sh | bash
```

Then [connect your iPhone](#-connect-your-iphone) and run:

```bash
ferret
```

The first launch asks for your language (Tiếng Việt / English) once and remembers it. Press <kbd>l</kbd> any time to switch.

<div align="center">
<img src="docs/screenshots/en-overview.png" alt="ferret overview: storage bar, largest app data, insights" width="100%">
</div>

## 🔌 Connect your iPhone

<img src="docs/connect-en.svg" alt="Plug in, unlock, tap Trust, run ferret" width="100%">

1. **Plug the iPhone into the Mac** with a cable that carries data. The one that came with the phone works; some cheap cables only charge. USB‑C or Lightning, any port, a hub is fine.
2. **Unlock the iPhone** and leave the screen on.
3. **The first time only**, the iPhone asks **“Trust This Computer?”**. Tap **Trust** and enter your passcode.
4. **Run `ferret`.** The phone's name shows at the top right and the storage bar fills in within a second.

> **Quick check:** when the connection works, the iPhone also appears in the Finder sidebar.
> ferret needs the cable; Wi‑Fi sync is not supported.

<details>
<summary><b>🩺 ferret can't see the iPhone?</b></summary>

<br>

| ferret says | Do this |
|---|---|
| *No iPhone found* | Unlock the phone. Try another cable or port (charge‑only cables carry no data). Check the iPhone shows in the Finder sidebar. |
| *iPhone is locked* | Unlock the screen, then press <kbd>r</kbd>. |
| *This iPhone does not trust this Mac yet* | Unplug, plug back in, unlock, tap **Trust**. Tapped **Don’t Trust** by mistake? On the iPhone: Settings → General → Transfer or Reset iPhone → Reset → **Reset Location & Privacy** (this also resets apps' location permissions), then plug in again. |
| Two iPhones plugged in | ferret uses the first one. Pick one with `ferret --udid <UDID>`. In Finder, select the iPhone and click the line under its name until it shows the UDID. |
| The iPhone asks for its passcode during the refresh wizard | That is expected: turning on backup encryption and restoring both need it. |

</details>

## ✨ What you get

<table>
<tr>
<td width="50%" valign="top">

**📊 A real storage readout**<br>
iOS, apps, photos & System Data, and free space, read straight from the phone in about a second.
Per-app sizes fill in at the back (~20 s) and are cached for next time.

</td>
<td width="50%" valign="top">

**🧹 Clean with a safety net**<br>
Crash and analytics logs are archived to your Mac first, then removed. Heavy apps can be
deleted and reinstalled (removed from the Mac), with a reinstall list of App Store links written *before* anything goes.

</td>
</tr>
<tr>
<td><img src="docs/screenshots/en-clean.png" alt="Clean tab"></td>
<td><img src="docs/screenshots/en-dryrun.png" alt="Dry-run result"></td>
</tr>
<tr>
<td width="50%" valign="top">

**🛠 Tools that go further**<br>
Restart the phone from the Mac and re-measure automatically. Force iOS to purge caches (unproven, it is measured before/after) with a
temporary filler file that is *always* deleted. Or run the full refresh wizard.

</td>
<td width="50%" valign="top">

**🌏 Two languages, one keypress**<br>
Vietnamese and English throughout the dashboard and the command line. Chosen once,
changed any time with <kbd>l</kbd> or `ferret lang`.

</td>
</tr>
<tr>
<td><img src="docs/screenshots/en-tools.png" alt="Tools tab"></td>
<td align="center"><img src="docs/screenshots/en-lang.png" alt="Language picker" width="92%"></td>
</tr>
</table>

## 🧭 How it works

<img src="docs/flow.svg" alt="How ferret works: iPhone → scan → diagnose → pick a tool → before/after" width="100%">

## 🔁 The real fix for bloated System Data

iOS does not let any computer look inside System Data or delete parts of it, so no Mac app can
clean it piece by piece. What *does* work every time is **erase and restore**: erasing throws the junk away,
restoring a backup brings back only your data. ferret turns that scary sequence into 7 checked steps:

<img src="docs/refresh.svg" alt="Refresh wizard: check, encrypt, back up, verify, you erase, restore, re-measure" width="100%">

- The backup must be **encrypted** (that is what keeps Keychain, Wi‑Fi passwords and Health data).
- It must pass **6 checks** and get an instant **APFS clone** before the erase step unlocks.
- **You** erase the phone in iPhone Settings. ferret never does it, so Apple ID and Find My stay in your hands.
- You can quit at any point and pick up where you left off.

Open it with <kbd>w</kbd> or the **Tools** tab.

## ⌨️ Commands

| Command | What it does |
|---|---|
| `ferret` | Open the dashboard in **dry-run** mode: look around, nothing is deleted. Pressing an action offers to reopen in `--apply` |
| `ferret --apply` | Allow real changes. Every one still asks for confirmation |
| `ferret status` | Print the storage bar and exit |
| `ferret --demo` | Try the dashboard with a simulated, bloated iPhone |
| `ferret lang [vi\|en]` | Change the language (no argument opens the picker) |
| `ferret update` | Update to the latest version from GitHub |
| `ferret uninstall` | Remove ferret (your history and backups are kept) |
| `ferret --version` | Show the version |

**Keys:** <kbd>r</kbd> rescan · <kbd>d</kbd> dry-run · <kbd>a</kbd> clean for real · <kbd>m</kbd> re-measure · <kbd>w</kbd> refresh wizard · <kbd>l</kbd> language · <kbd>q</kbd> quit · <kbd>Space</kbd> select

## 🛡 Safety

- **Dry-run by default.** Real changes need `--apply` *and* a confirmation dialog whose focus starts on **Cancel**.
- **Nothing runs on the iPhone.** ferret talks to it over the cable with Apple's own protocols (via `pymobiledevice3`).
- **Crash logs are archived** to `~/Library/Application Support/ferret/crashlogs` before they are removed.
- **Delete & reinstall writes a reinstall list first**, with App Store links. Chat apps that keep data on the phone (Zalo, WeChat, WhatsApp, Telegram…) are flagged *careful*.
- **The cache purge filler** lives at `/.ferret-purge-filler`, is deleted when the run ends, fails or is stopped, and is removed on the next scan if anything was ever left.
- **Backups are never overwritten or deleted.** An older backup is renamed. Passwords are typed by you and never stored.
- **Network:** ferret checks GitHub for a newer version at most once a day. Nothing about you or your phone is sent.

## 🤔 What is inside System Data?

Whatever iOS cannot put under an app, photos or messages: stuck iCloud sync caches, half-downloaded or failed
iOS updates, runaway logs, Safari / streaming / keyboard caches, and leftovers that some iOS versions simply fail
to clean. Because iOS keeps that area locked, ferret shows it as one honest number
(*used − iOS − apps*) and points you at the steps that shrink it, measuring each one.

## Requirements

- A Mac (Apple silicon or Intel) and a cable for the iPhone.
- The iPhone unlocked and trusting this Mac.
- Nothing else: the installer brings [uv](https://docs.astral.sh/uv/), which brings Python 3.13 for ferret alone.

## Uninstall

```bash
ferret uninstall
```

or, without ferret on your PATH:

```bash
curl -fsSL https://raw.githubusercontent.com/hoaiphongdev/ferret/main/install.sh | bash -s -- --uninstall
```

Your data stays in `~/Library/Application Support/ferret` until you delete that folder.

## Credits

Built on [pymobiledevice3](https://github.com/doronz88/pymobiledevice3), [Textual](https://github.com/Textualize/textual) and [Rich](https://github.com/Textualize/rich).
The dry-run-first spirit comes from [Mole](https://github.com/tw93/Mole), the Mac cleaner.
ferret is not affiliated with Apple. iPhone and iOS are trademarks of Apple Inc.

<div align="center"><sub>MIT License · made with ♥ for iPhones that ran out of room</sub></div>
