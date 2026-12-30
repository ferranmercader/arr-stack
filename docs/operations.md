# Operations

## Updating

Versions are pinned in `compose.yaml`. Dependabot opens a pull request when a new one is released, and CI deploys the full stack with it.

```bash
make backup
git pull
make update
make verify
```

Always make the backup: applications upgrade their database on start, and an older version may not open it afterwards.

## Backing up

```bash
make backup
```

This stops the stack, saves `.env` and `CONFIG_ROOT` to `backups/arr-stack-<date>.tar.gz`, and starts it again. Your media is not included. The archive contains your credentials, so keep it private, and keep a copy on another machine.

## Restoring

On a clean checkout of the repository:

```bash
tar -xzf arr-stack-<date>.tar.gz    # extracts .env and the config folder
```

If `CONFIG_ROOT` is not `./config`, move the extracted folder to that path. Then:

```bash
make setup up verify
```

## Changing the password

`ADMIN_PASSWORD` is used when the applications are first configured. To change it later, change it in Jellyfin (Seerr uses the same account), qBittorrent and Bazarr, set it in `.env`, and run `make configure`, which updates Radarr, Sonarr, Lidarr and Prowlarr. Then update the qBittorrent password in the download client settings of Radarr, Sonarr and Lidarr, and run `make verify`.

## Removing everything

```bash
make down
```

This keeps your data. To erase the settings too, delete `CONFIG_ROOT` and `.env`. Media stays in `DATA_ROOT` until you delete it yourself.
