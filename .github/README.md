# McGames

A free launcher that plays your Windows games from Steam, Epic Games and GOG on a Mac with Apple silicon.
It sets up Wine, picks the graphics settings for each game and starts it with one button.

Made by [OlexiMakee](https://github.com/OlexiMakee).

## What it does

- One library for Steam, Epic and GOG, with a compatibility score for each game.
- Every card shows at a glance: Mac or Windows, the store, and the extra launcher the game starts through. The size is shown before you install.
- A quiet bar shows the running game, downloads and which store programs are open and why. Games started from those programs are noticed too.
- **Play** prepares everything a game needs: DirectX translator, graphics level, monitor, extra launchers.
- Numbers around the MacBook's notch during play: FPS, GPU, CPU, RAM, VRAM, SWAP.
- DualSense works as an Xbox controller with vibration.
- The game follows its window to another monitor (GTA V).
- **Kill all** ends everything when a game hangs.
- English and Ukrainian, six themes.

## Install

You need a Mac with Apple silicon, macOS 15 or newer, about 5 GB of free space plus the games.

```bash
git clone https://github.com/OlexiMakee/mcgames.git
```

```bash
./mcgames/Install.command
```

The installer builds **McGames.app** on your Mac and puts it into Applications. The `mcgames` folder is not needed afterwards.

At the first start McGames asks where Windows games should live: it offers to create `Games Windows` in your home folder, or you
choose another one, also on an external disk (APFS or Mac OS Extended). Then it checks every part and gets only what is missing:

| Part | From |
|---|---|
| Rosetta, command line tools | Apple, you confirm both |
| [Whisky](https://github.com/frankea/Whisky) 3.10.6 with Wine engine 4.8.11 | GitHub, checksum verified |
| [DXMT](https://github.com/3Shain/dxmt) 0.81 | GitHub, checksum verified |
| Steam for Windows | Valve |
| Python 3.14, only inside the app | [uv](https://github.com/astral-sh/uv) |
| [legendary](https://github.com/derrod/legendary) for Epic Games, [zig](https://ziglang.org) for the helpers | PyPI |
| [gogdl](https://github.com/Heroic-Games-Launcher/heroic-gogdl) for GOG | GitHub |

Then the app opens. Sign in to Steam, Epic or GOG there, and install a game.

If you use Whisky for other things: the installer changes its Wine engine for all bottles (DXMT 0.81 and a fix for a black
screen). The original files are kept in `data/backup` in your games folder.

DirectX 12 games also need Apple's Game Porting Toolkit. Apple gives it only after you sign in with your own Apple ID. Press **Get Game Porting
Toolkit** on the game's page: Apple's page opens, you download the file, and McGames finds it in Downloads and installs it.

### Update

McGames tells you in its side menu when a new version is out. Quit McGames and run this in the `mcgames` folder (if you deleted the folder,
install again as above; games and settings stay):

```bash
git pull && ./Install.command
```

To remove it: **Settings, Remove McGames**. It asks what else should go: Windows with its games and saves, settings, Whisky with Wine.
Nothing of that is ticked beforehand, and everything goes to the Trash first. Dragging the app to the Trash works too and leaves your games folder as it is.

## Tested games

On a MacBook Pro M4 with 16 GB, macOS 26.5: Dark Souls: Remastered, The Witcher 3 (DirectX 11 version), GTA V (story mode), Portal,
Little Nightmares, Mass Effect Legendary Edition. Macs with less memory are not tested; big games may stutter there.
Other games start with settings from public compatibility databases. Online games with anti-cheat mostly do not work.

The launcher says that a game failed only after it failed in your own tests. Otherwise it shows what others report:
[MacGamingDB](https://macgamingdb.app), [Highball](https://gethighball.com) (CC0), [AppleGamingWiki](https://www.applegamingwiki.com),
[PCGamingWiki](https://www.pcgamingwiki.com), [Bridgeplay](https://bridgeplay.dev), the Whisky game database, and for Linux
[ProtonDB](https://www.protondb.com) through Highball (ODbL 1.0).

## Your data

Everything stays on your Mac. There is no telemetry. The launcher asks Steam, Epic, GOG and public compatibility databases about games in your
library, and GitHub whether a newer McGames is out. Sign-ins happen on the Steam, Epic and GOG side; the launcher never sees your password.

## Support

If it helped you, you can thank the author. The same links are in the app under **Settings, Support the project**.

- [Monobank](https://send.monobank.ua/jar/7QxQpkhNNP)
- Bitcoin (BTC): `15x9GNpPsuVoiyo8y5rCyzRG9yGwZX7ENo`
- Ethereum (ETH): `0x0eba725177d283d9ee4538856e7b95f7bc92e481`
- USDT (Ethereum, ERC-20): `0x0eba725177d283d9ee4538856e7b95f7bc92e481`

## Licence

[MIT](../LICENSE): use, change and share it freely, but keep the author's name. The Quantico font is under the
[SIL Open Font License](../launcher/web/Quantico-OFL.txt). Whisky, Wine, DXMT, legendary, gogdl and zig have their own licences and are
downloaded, not included. The project is not connected with Apple, Valve, Epic Games, GOG, Rockstar Games, Ubisoft, Electronic Arts, Blizzard or Sony. Store icons come from
[Simple Icons](https://github.com/simple-icons/simple-icons) (CC0); the marks belong to their owners.

How it works inside: [launcher/README.md](../launcher/README.md). Rules for changes, for people and AI agents: [launcher/AGENTS.md](../launcher/AGENTS.md).
Every update is tested on GitHub and installed there from nothing on a clean Mac: [checks](https://github.com/OlexiMakee/mcgames/actions).
