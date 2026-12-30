<div align="center">

# arr-stack

**A complete, self-hosted media server that deploys and configures itself.**

Request, download, organise, subtitle and stream, with every application<br>
already connected to the others and all torrent traffic locked behind a VPN.

[![CI](https://github.com/ferranmercader/arr-stack/actions/workflows/ci.yml/badge.svg)](https://github.com/ferranmercader/arr-stack/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[Quick start](#quick-start) · [How it works](#how-it-works) · [Applications](#applications) · [Documentation](#documentation)

<img src="docs/assets/architecture.svg" alt="Architecture: Seerr sends movie and series requests to Radarr and Sonarr, and music is added directly in Lidarr. They search through Prowlarr and download with qBittorrent behind a VPN. Files are hardlinked into the library and streamed by Jellyfin." width="100%">

</div>

## Why this one

Most stacks give you containers and leave you an afternoon of copying API keys between eight web pages. Here, that part is code.

- **One command.** `make deploy` generates credentials, starts everything, connects the applications and checks the result.
- **One login.** The same user and password work in every application.
- **A tested kill switch.** qBittorrent has no network of its own. If the VPN drops, it has no internet, and CI proves it on every change.
- **No wasted disk.** Downloads and library share one filesystem, so an imported file keeps seeding without taking up space twice.
- **Safe to run again.** Setup only adds what is missing and never overwrites your changes.
- **Unprivileged.** Every application runs as your user with no Linux capabilities. Only the VPN container can change network settings.

## Quick start

You need Linux with [Docker Engine](https://docs.docker.com/engine/install/) and Compose 2.24 or later, `git`, `make`, `openssl` 3, and a WireGuard key from a VPN provider ([how to get one](docs/vpn.md)).

**1. Get the project**

```bash
git clone https://github.com/ferranmercader/arr-stack.git
cd arr-stack
cp .env.example .env
```

**2. Edit section 1 of `.env`**

| Variable | What to put |
| --- | --- |
| `WIREGUARD_PRIVATE_KEY` | The private key from your VPN provider |
| `PUID`, `PGID` | Your user and group, as shown by `id` |
| `DATA_ROOT` | Where media and downloads live |
| `TZ`, `SUBTITLE_LANGUAGES` | Your time zone and languages |

**3. Deploy**

```bash
make deploy
```

It ends with a check of every connection:

```text
Checks
  ✓ qBittorrent accepts the login
  ✓ Radarr can write to its library
  ✓ Radarr → qBittorrent
  ✓ Sonarr can write to its library
  ✓ Sonarr → qBittorrent
  ✓ Lidarr can write to its library
  ✓ Lidarr → qBittorrent
  ✓ Prowlarr → Radarr, Sonarr, Lidarr
  ✓ Bazarr → Radarr, Sonarr
  ✓ Jellyfin libraries
  ✓ Seerr → Jellyfin, Radarr, Sonarr
  ✓ Hardlinks between downloads and media

12 of 12 checks passed.
```

**4. Make it yours**

1. Run `make vpn-check` to see that qBittorrent uses a different public IP from yours.
2. Open Prowlarr and add your indexers. They reach Radarr, Sonarr and Lidarr on their own. *Internet Archive* is a good first one: it needs no account and has plenty of public domain films.
3. Open Bazarr and add a subtitle provider. After that it works on its own; you only go back to search for a subtitle by hand.
4. Open Seerr and request a film or series. For music, open Lidarr and add an artist.

The login is `ADMIN_USER` and `ADMIN_PASSWORD` in your `.env`.

## How it works

Follow the numbers in the diagram:

| | Step | What happens |
| :-: | --- | --- |
| **1** | Request | You pick a film or series in Seerr. Seerr does not handle music, so you add artists directly in Lidarr. |
| **2** | Manage | Seerr hands it to Radarr or Sonarr, which know what you have and which quality you want. |
| **3** | Search | Prowlarr searches all your indexers and returns the results. |
| **4** | Download | The best match goes to qBittorrent, which only reaches the internet through Gluetun. |
| **5** | Import | The finished file is renamed and hardlinked into the library. Bazarr learns about it from Radarr or Sonarr, finds subtitles online and saves them next to it. |
| **6** | Watch | Jellyfin detects the new file and streams it to your devices. |

<details>
<summary><b>The same process, message by message</b></summary>

```mermaid
sequenceDiagram
    autonumber
    actor You
    participant Seerr
    participant Radarr
    participant Prowlarr
    participant qBittorrent as qBittorrent + VPN
    participant Jellyfin

    You->>Seerr: Request a film
    Seerr->>Radarr: Add and search
    Radarr->>Prowlarr: Search indexers
    Prowlarr-->>Radarr: Releases found
    Radarr->>qBittorrent: Download the best match
    qBittorrent-->>Radarr: Finished
    Radarr->>Radarr: Rename and hardlink into the library
    Jellyfin->>Jellyfin: Detect the new file
    Seerr-->>You: Available
    You->>Jellyfin: Play
```

</details>

### One command, four steps

```mermaid
flowchart LR
    A["<b>setup</b><br>credentials, folders,<br>GPU detection"] --> B["<b>up</b><br>start and wait<br>until healthy"] --> C["<b>configure</b><br>connect the apps<br>through their APIs"] --> D["<b>verify</b><br>test every<br>connection"]
```

Each step is also a command of its own, such as `make verify`.

## Applications

| Application | Purpose | Address |
| --- | --- | --- |
| [Seerr](https://github.com/seerr-team/seerr) | Request films and series | `http://<server>:5055` |
| [Jellyfin](https://jellyfin.org) | Watch and listen | `http://<server>:8096` |
| [Radarr](https://radarr.video) | Manage films | `http://<server>:7878` |
| [Sonarr](https://sonarr.tv) | Manage series | `http://<server>:8989` |
| [Lidarr](https://lidarr.audio) | Manage music | `http://<server>:8686` |
| [Prowlarr](https://prowlarr.com) | Manage indexers | `http://<server>:9696` |
| [Bazarr](https://www.bazarr.media) | Find subtitles | `http://<server>:6767` |
| [qBittorrent](https://www.qbittorrent.org) | Download | `http://<server>:8080` |
| [Gluetun](https://github.com/qdm12/gluetun) | VPN and kill switch | none |

Ports can be changed in `.env`. The web interfaces use plain HTTP and are meant for your home network: do not open these ports on your router. For access from outside, use a private network such as Tailscale or a reverse proxy with HTTPS.

## Everyday commands

| Command | What it does |
| --- | --- |
| `make status` | Show the state of each container |
| `make logs` | Follow the logs |
| `make verify` | Test every connection again |
| `make vpn-check` | Compare your public IP with qBittorrent's |
| `make backup` | Save `.env` and all settings to `backups/` |
| `make update` | Apply the versions in `compose.yaml` |
| `make down` | Stop everything and keep your data |

## Repository layout

```text
arr-stack/
├── compose.yaml            All services, with pinned versions
├── compose.gpu.yaml        Hardware transcoding (enabled when a GPU is found)
├── .env.example            Every setting, documented
├── Makefile                Shortcuts for the commands above
├── scripts/
│   ├── setup.sh            Credentials, folders and seed settings
│   ├── stack.py            Connects the applications and verifies them
│   ├── vpn-check.sh        Compares public IP addresses
│   └── backup.sh           Consistent backup of all settings
├── tests/
│   ├── integration.sh      Deploys everything from zero, twice
│   └── killswitch.sh       Proves there is no internet without the VPN
└── docs/
```

## Documentation

- [Architecture](docs/architecture.md): the design decisions and their reasons
- [VPN](docs/vpn.md): getting a key, port forwarding, other providers
- [Operations](docs/operations.md): updates, backups and restoring
- [TrueNAS](docs/truenas.md): running the stack as a TrueNAS app
- [Troubleshooting](docs/troubleshooting.md): common problems and their fixes

## Legal notice

This project configures general-purpose, open source software. It includes no content and no indexers. You are responsible for what you download and for following the law where you live.

## License

[MIT](LICENSE). Each application keeps its own license.
