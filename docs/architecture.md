# Architecture

The decisions behind the stack, and what each one costs.

## One filesystem for downloads and media

```text
DATA_ROOT/                 mounted as /data
├── torrents/              written by qBittorrent
│   ├── movies/
│   ├── tv/
│   └── music/
└── media/                 written by Radarr, Sonarr and Lidarr
    ├── movies/
    ├── tv/
    └── music/
```

A hardlink is a second name for the same file. When Radarr imports a download, the film appears in `media/` under a clean name while qBittorrent keeps seeding the original from `torrents/`. The data is on disk once.

Hardlinks only work inside one mount, so every application that handles files mounts the whole of `/data`, never `torrents` and `media` separately. Because the path is the same in every container, no path mapping is needed either.

Jellyfin is the exception. It only reads, so it gets `media/` alone, read-only.

**Cost:** downloads and library cannot live on different disks, unless a pool joins them.

## qBittorrent has no network

qBittorrent uses `network_mode: service:gluetun`: it lives inside Gluetun's network. Gluetun's firewall drops everything that does not go through the tunnel, so there is no setting in qBittorrent that could cause a leak.

[`tests/killswitch.sh`](../tests/killswitch.sh) starts the real Gluetun with a VPN server that does not exist and confirms that a container behind it cannot reach the internet.

**Cost:** other containers reach qBittorrent as `gluetun:8080`, and it has to restart when Gluetun is recreated. Compose takes care of that.

Only qBittorrent uses the VPN. Searches made by Prowlarr, subtitles found by Bazarr and metadata requests leave through your normal connection.

## Configuration as code, through the APIs

Copying ready-made databases would be faster, but they break between versions and may carry secrets. Instead, [`scripts/stack.py`](../scripts/stack.py) uses the same APIs as the web interfaces:

- It reads the current state and only adds what is missing, so it can run at any time.
- It uses each application's own connection test, so a wrong setting fails immediately.
- It uses only the Python standard library and runs in a container, so the host needs no Python.

Two files are written before the first start, because those applications cannot receive their credentials any other way: the qBittorrent login and the Bazarr API key.

**Cost:** a major update of an application can change its API. The integration test detects this before a new version is merged.

## Security

| Measure | Detail |
| --- | --- |
| Unprivileged containers | Applications run as `PUID:PGID`, with no capabilities and `no-new-privileges` |
| Generated secrets | Random password and API keys, stored in `.env` with mode `600` and ignored by git |
| Login everywhere | No application is open to the local network without a password |
| Pinned versions | An update is always a change in git, never a surprise |
| Secret scanning | CI searches the whole history for leaked credentials |

`gluetun` is the only container with an extra capability, `NET_ADMIN`, which it needs to create the tunnel.
