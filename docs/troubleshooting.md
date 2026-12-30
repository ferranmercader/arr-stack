# Troubleshooting

Start with `make status` and `make verify`: the first shows which container has a problem, the second which connection.

## Gluetun is unhealthy, or qBittorrent does not start

qBittorrent waits for the VPN. See what Gluetun says:

```bash
docker compose logs gluetun
```

- **No server found:** the countries in `VPN_COUNTRIES` have no server with the features you asked for. Add more countries, or set `VPN_PORT_FORWARDING=off`.
- **Timeouts that repeat:** the key is wrong, expired, or was created without NAT-PMP. Create a new one.
- **`/dev/net/tun` does not exist:** run `sudo modprobe tun`.

## qBittorrent is stopped after a reboot

After a reboot, Docker starts containers without respecting their dependencies, so qBittorrent may try to start before Gluetun's network exists. Start the stack again:

```bash
make up
```

## Files are copied instead of hardlinked

`make verify` checks this. It fails when `torrents` and `media` are on different filesystems, for example on two disks or two ZFS datasets. Put both under a single one.

## Permission denied

The folders do not belong to `PUID:PGID`. Compare the two:

```bash
grep -E '^P[UG]ID' .env
ls -ln data
```

Fix the value in `.env`, or change the owner of the folder.

## A download finishes but is not imported

Open **Activity → Queue** in Radarr, Sonarr or Lidarr, which shows the reason. The usual ones are a release packed in RAR or ZIP files, which must be extracted by hand, and a name that does not match, which **Manual Import** solves.

## An indexer does not reach Radarr, Sonarr or Lidarr

Prowlarr only sends an indexer to the applications whose categories it covers. After repeated errors, it also pauses an indexer for a while. Open the indexer in Prowlarr and press **Test** to try again.

## Bazarr finds no subtitles

A new installation has no providers. Add at least one in **Settings → Providers**. Bazarr shows "All providers are throttled" when the list is empty too.

## A port is already in use

Change it in `.env` and run `make up`. Connections between applications are not affected.
