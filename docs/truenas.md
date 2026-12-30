# TrueNAS

TrueNAS 24.10 and later runs apps with Docker Compose, so the stack can be installed as a custom app and managed from the web interface.

> [!NOTE]
> The design comes from a stack that runs on TrueNAS, but CI tests this repository on Ubuntu, not on TrueNAS.

## 1. Prepare the datasets

Create two datasets, for example `tank/arr-stack` for this repository and its settings, and `tank/data` for media and downloads. Do not create child datasets inside `tank/data`: each dataset is a separate filesystem, and hardlinks would stop working.

## 2. Set up

In a shell on the server:

```bash
cd /mnt/tank/arr-stack
sudo git clone https://github.com/ferranmercader/arr-stack.git .
sudo cp .env.example .env
sudo nano .env
```

Use absolute paths and the `apps` user:

```ini
PUID=568
PGID=568
DATA_ROOT=/mnt/tank/data
CONFIG_ROOT=/mnt/tank/arr-stack/config
```

TrueNAS uses ports 80 and 443 for itself; the defaults here do not conflict with them. Then run:

```bash
sudo ./scripts/setup.sh
```

If `tank/data` already existed, make sure the `apps` user can write to it.

## 3. Install the app

Go to **Apps → Discover Apps → ⋮ → Install via YAML**, name it `arr-stack` and paste:

```yaml
services: {}
include:
  - path:
      - /mnt/tank/arr-stack/compose.yaml
      # - /mnt/tank/arr-stack/compose.gpu.yaml   # Intel or AMD GPU
    env_file: /mnt/tank/arr-stack/.env
```

## 4. Connect the applications

TrueNAS adds `ix-` to the project name:

```bash
cd /mnt/tank/arr-stack
sudo docker compose -p ix-arr-stack run --rm --no-deps stack configure
sudo docker compose -p ix-arr-stack run --rm --no-deps stack verify
```

From here on, start, stop and update the app from the web interface. The `make` commands are for installations without TrueNAS.
