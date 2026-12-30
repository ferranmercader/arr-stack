"""Connects the applications of the stack to each other, and checks the result.

Usage (from the repository root):
    docker compose run --rm stack configure
    docker compose run --rm stack verify

`configure` can be run at any time: it only adds what is missing and leaves
anything you changed in the web interfaces alone. Standard library only.
"""

import http.cookiejar
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ADMIN_USER = os.environ["ADMIN_USER"]
ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]
SUBTITLE_LANGUAGES = [
    code.strip() for code in os.environ["SUBTITLE_LANGUAGES"].split(",") if code.strip()
]

QBITTORRENT_HOST, QBITTORRENT_PORT = "gluetun", 8080  # shares Gluetun's network
QUALITY_PROFILE = "HD-1080p"  # default profile for requests made in Seerr

QBITTORRENT_PREFERENCES = {
    "save_path": "/data/torrents",
    "auto_tmm_enabled": True,  # save each category in its own folder
    "upnp": False,  # the VPN forwards the port, not the router
    "max_ratio_enabled": True,
    "max_ratio": 2,
    "max_seeding_time_enabled": True,
    "max_seeding_time": 7 * 24 * 60,
    "dont_count_slow_torrents": True,  # stalled torrents must not block the queue
}


# ── Output ───────────────────────────────────────────────────────────────────


def section(title):
    print(f"\n\033[1m{title}\033[0m")


def changed(message):
    print(f"  \033[32m+\033[0m {message}")


def unchanged(message):
    print(f"  \033[90m=\033[0m \033[90m{message}\033[0m")


# ── HTTP ─────────────────────────────────────────────────────────────────────


class ApiError(Exception):
    pass


class Client:
    """Minimal JSON client that keeps cookies between requests."""

    def __init__(self, base_url, headers=None):
        self.base_url = base_url
        self.headers = headers or {}
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def request(self, method, path, body=None, form=None):
        headers = dict(self.headers)
        data = None
        if form is not None:
            data = urllib.parse.urlencode(form, doseq=True).encode()
        elif body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            self.base_url + path, data=data, headers=headers, method=method
        )
        try:
            with self.opener.open(request, timeout=90) as response:
                self.last_url = response.url
                content = response.read()
        except urllib.error.HTTPError as error:
            detail = error.read().decode(errors="replace")[:500]
            raise ApiError(f"{method} {self.base_url}{path}: {error.code} {detail}") from error
        except OSError as error:
            raise ApiError(f"{method} {self.base_url}{path}: {error}") from error
        try:
            return json.loads(content)
        except ValueError:
            return content.decode(errors="replace")

    def get(self, path):
        return self.request("GET", path)

    def post(self, path, body=None, form=None):
        return self.request("POST", path, body, form)

    def put(self, path, body=None):
        return self.request("PUT", path, body)


# ── Radarr, Sonarr, Lidarr and Prowlarr ──────────────────────────────────────


class Servarr(Client):
    """The four applications share the same API design."""

    def __init__(self, name, port, api, library=None, category_field=None):
        self.name = name
        self.port = port
        self.url = f"http://{name.lower()}:{port}"
        self.api_key = os.environ[f"{name.upper()}_API_KEY"]
        self.library = library
        self.category_field = category_field
        super().__init__(f"{self.url}/api/{api}", {"X-Api-Key": self.api_key})

    @property
    def root_folder(self):
        return f"/data/media/{self.library}"

    def ensure_login(self):
        login = Client(self.url)
        login.post("/login", form={"username": ADMIN_USER, "password": ADMIN_PASSWORD})
        if "loginFailed" not in login.last_url:
            return unchanged("Login")
        host = self.get("/config/host")
        host.update(
            username=ADMIN_USER,
            password=ADMIN_PASSWORD,
            passwordConfirmation=ADMIN_PASSWORD,
        )
        self.put(f"/config/host/{host['id']}", host)
        changed(f"Login for {ADMIN_USER}")

    def ensure_from_schema(self, resource, implementation, name, fields, **extra):
        """Adds a download client or application from the app's own template."""
        if any(item["implementation"] == implementation for item in self.get(resource)):
            return unchanged(name)
        template = next(
            item
            for item in self.get(f"{resource}/schema")
            if item["implementation"] == implementation
        )
        template.pop("presets", None)
        known = {field["name"] for field in template["fields"]}
        if missing := fields.keys() - known:
            raise ApiError(f"{self.name} {implementation} has no fields {sorted(missing)}")
        for field in template["fields"]:
            if field["name"] in fields:
                field["value"] = fields[field["name"]]
        # The application tests the connection before accepting it.
        self.post(resource, {**template, "name": name, **extra})
        changed(name)

    def ensure_root_folder(self):
        if any(f["path"].rstrip("/") == self.root_folder for f in self.get("/rootfolder")):
            return unchanged(f"Library {self.root_folder}")
        folder = {"path": self.root_folder}
        if self.name == "Lidarr":
            folder.update(
                name="Music",
                defaultQualityProfileId=self.get("/qualityprofile")[0]["id"],
                defaultMetadataProfileId=self.get("/metadataprofile")[0]["id"],
                defaultMonitorOption="all",
                defaultNewItemMonitorOption="all",
                defaultTags=[],
            )
        self.post("/rootfolder", folder)
        changed(f"Library {self.root_folder}")

    def ensure_renaming(self):
        option = {
            "Radarr": "renameMovies",
            "Sonarr": "renameEpisodes",
            "Lidarr": "renameTracks",
        }[self.name]
        naming = self.get("/config/naming")
        if naming[option]:
            return unchanged("File renaming")
        self.put(f"/config/naming/{naming['id']}", {**naming, option: True})
        changed("File renaming")

    def ensure_download_client(self):
        self.ensure_from_schema(
            "/downloadclient",
            "QBittorrent",
            "qBittorrent",
            {
                "host": QBITTORRENT_HOST,
                "port": QBITTORRENT_PORT,
                "username": ADMIN_USER,
                "password": ADMIN_PASSWORD,
                self.category_field: self.library,
            },
            enable=True,
        )


RADARR = Servarr("Radarr", 7878, "v3", "movies", "movieCategory")
SONARR = Servarr("Sonarr", 8989, "v3", "tv", "tvCategory")
LIDARR = Servarr("Lidarr", 8686, "v1", "music", "musicCategory")
PROWLARR = Servarr("Prowlarr", 9696, "v1")
MANAGERS = (RADARR, SONARR, LIDARR)


# ── The other applications ───────────────────────────────────────────────────


def qbittorrent_client():
    client = Client(f"http://{QBITTORRENT_HOST}:{QBITTORRENT_PORT}/api/v2")
    client.post("/auth/login", form={"username": ADMIN_USER, "password": ADMIN_PASSWORD})
    client.get("/app/preferences")  # fails here when the login was rejected
    return client


def bazarr_client():
    return Client("http://bazarr:6767/api", {"X-API-KEY": os.environ["BAZARR_API_KEY"]})


def jellyfin_client():
    identity = (
        'MediaBrowser Client="arr-stack", Device="arr-stack", DeviceId="arr-stack", Version="1"'
    )
    return Client("http://jellyfin:8096", {"Authorization": identity})


def jellyfin_login(client):
    session = client.post(
        "/Users/AuthenticateByName", {"Username": ADMIN_USER, "Pw": ADMIN_PASSWORD}
    )
    client.headers["Authorization"] += f', Token="{session["AccessToken"]}"'


def configure_qbittorrent():
    client = qbittorrent_client()
    current = client.get("/app/preferences")
    # These are defaults for a new installation, so later changes are respected.
    if current["save_path"].rstrip("/") == QBITTORRENT_PREFERENCES["save_path"]:
        unchanged("Preferences")
    else:
        client.post("/app/setPreferences", form={"json": json.dumps(QBITTORRENT_PREFERENCES)})
        changed("Preferences")
    categories = client.get("/torrents/categories")
    for app in MANAGERS:
        if app.library in categories:
            unchanged(f"Category {app.library}")
            continue
        client.post(
            "/torrents/createCategory",
            form={"category": app.library, "savePath": f"/data/torrents/{app.library}"},
        )
        changed(f"Category {app.library}")


def configure_bazarr():
    client = bazarr_client()
    general = client.get("/system/settings")["general"]
    if general["use_radarr"] and general["use_sonarr"]:
        unchanged("Radarr and Sonarr")
    else:
        form = {
            "settings-auth-type": "form",
            "settings-auth-username": ADMIN_USER,
            "settings-auth-password": ADMIN_PASSWORD,
        }
        for app in (RADARR, SONARR):
            name = app.name.lower()
            form |= {
                f"settings-general-use_{name}": "true",
                f"settings-{name}-ip": name,
                f"settings-{name}-port": app.port,
                f"settings-{name}-apikey": app.api_key,
            }
        client.post("/system/settings", form=form)
        changed("Radarr and Sonarr")

    if client.get("/system/languages/profiles"):
        return unchanged("Subtitle languages")
    profile = {
        "profileId": 1,
        "name": "Default",
        "items": [
            {
                "id": position,
                "language": code,
                "forced": "False",
                "hi": "False",
                "audio_exclude": "False",
                "audio_only_include": "False",
            }
            for position, code in enumerate(SUBTITLE_LANGUAGES, start=1)
        ],
        "cutoff": None,
        "mustContain": [],
        "mustNotContain": [],
        "originalFormat": False,
        "tag": None,
    }
    client.post(
        "/system/settings",
        form={
            "languages-enabled": SUBTITLE_LANGUAGES,
            "languages-profiles": json.dumps([profile]),
            "settings-general-serie_default_enabled": "true",
            "settings-general-serie_default_profile": 1,
            "settings-general-movie_default_enabled": "true",
            "settings-general-movie_default_profile": 1,
        },
    )
    changed(f"Subtitle languages: {', '.join(SUBTITLE_LANGUAGES)}")


def configure_jellyfin():
    client = jellyfin_client()
    if client.get("/System/Info/Public")["StartupWizardCompleted"]:
        unchanged(f"Administrator {ADMIN_USER}")
    else:
        client.get("/Startup/User")  # creates the initial user that is renamed below
        client.post("/Startup/User", {"Name": ADMIN_USER, "Password": ADMIN_PASSWORD})
        client.post("/Startup/RemoteAccess", {"EnableRemoteAccess": True})
        client.post("/Startup/Complete")
        changed(f"Administrator {ADMIN_USER}")
    jellyfin_login(client)

    existing = {library["Name"] for library in client.get("/Library/VirtualFolders")}
    for name, kind, folder in (
        ("Movies", "movies", "movies"),
        ("Series", "tvshows", "tv"),
        ("Music", "music", "music"),
    ):
        if name in existing:
            unchanged(f"Library {name}")
            continue
        query = urllib.parse.urlencode(
            {"name": name, "collectionType": kind, "refreshLibrary": "true"}
        )
        options = {
            "EnableRealtimeMonitor": True,
            "PathInfos": [{"Path": f"/media/{folder}"}],
        }
        client.post(f"/Library/VirtualFolders?{query}", {"LibraryOptions": options})
        changed(f"Library {name}")

    if method := os.environ.get("HARDWARE_ACCELERATION"):
        encoding = client.get("/System/Configuration/encoding")
        if encoding["HardwareAccelerationType"] != "none":
            return unchanged("Hardware transcoding")
        encoding.update(HardwareAccelerationType=method, EnableHardwareEncoding=True)
        client.post("/System/Configuration/encoding", encoding)
        changed(f"Hardware transcoding ({method})")


def seerr_client():
    """Signs in to Seerr. The first sign-in also links it to Jellyfin."""
    client = Client("http://seerr:5055/api/v1")
    credentials = {"username": ADMIN_USER, "password": ADMIN_PASSWORD}
    try:
        client.post("/auth/jellyfin", credentials)
    except ApiError:
        if client.get("/settings/public")["initialized"]:
            raise
        server = {
            "hostname": "jellyfin",
            "port": 8096,
            "useSsl": False,
            "urlBase": "",
            "serverType": 2,  # Jellyfin
            "email": f"{ADMIN_USER}@localhost",
        }
        client.post("/auth/jellyfin", credentials | server)
    return client


def configure_seerr():
    client = seerr_client()
    libraries = client.get("/settings/jellyfin/library")
    if any(library["enabled"] for library in libraries):
        unchanged("Jellyfin libraries")
    else:
        client.post("/settings/jellyfin/library/sync")
        for library in client.get("/settings/jellyfin/library"):
            client.put(f"/settings/jellyfin/library/{library['id']}", {"enabled": True})
        changed("Jellyfin libraries")

    for app in (RADARR, SONARR):
        path = f"/settings/{app.name.lower()}"
        if client.get(path):
            unchanged(app.name)
            continue
        profiles = app.get("/qualityprofile")
        profile = next((p for p in profiles if p["name"] == QUALITY_PROFILE), profiles[0])
        server = {
            "name": app.name,
            "hostname": app.name.lower(),
            "port": app.port,
            "apiKey": app.api_key,
            "useSsl": False,
            "baseUrl": "",
            "activeProfileId": profile["id"],
            "activeProfileName": profile["name"],
            "activeDirectory": app.root_folder,
            "is4k": False,
            "isDefault": True,
            "syncEnabled": True,
            "preventSearch": False,
        }
        if app is RADARR:
            server["minimumAvailability"] = "released"
        else:
            server["enableSeasonFolders"] = True
        client.post(path, server)
        changed(app.name)

    if client.get("/settings/public")["initialized"]:
        return unchanged("Setup completed")
    client.post("/settings/initialize")
    changed("Setup completed")


def configure():
    section("qBittorrent")
    configure_qbittorrent()
    for app in MANAGERS:
        section(app.name)
        app.ensure_login()
        app.ensure_root_folder()
        app.ensure_renaming()
        app.ensure_download_client()
    section("Prowlarr")
    PROWLARR.ensure_login()
    for app in MANAGERS:
        PROWLARR.ensure_from_schema(
            "/applications",
            app.name,
            app.name,
            {"prowlarrUrl": PROWLARR.url, "baseUrl": app.url, "apiKey": app.api_key},
            syncLevel="fullSync",
        )
    section("Bazarr")
    configure_bazarr()
    section("Jellyfin")
    configure_jellyfin()
    section("Seerr")
    configure_seerr()
    print("\nEverything is connected. Next: add your indexers in Prowlarr.")


# ── Verification ─────────────────────────────────────────────────────────────


def check_root_folder(app):
    folders = {f["path"].rstrip("/"): f for f in app.get("/rootfolder")}
    assert app.root_folder in folders, f"{app.root_folder} is not configured"
    assert folders[app.root_folder]["accessible"], f"{app.root_folder} is not accessible"


def check_connections(app, resource, expected):
    items = app.get(resource)
    assert len(items) >= expected, f"{len(items)} of {expected} configured"
    results = app.post(f"{resource}/testall")
    failed = [r for r in results if not r["isValid"]]
    assert not failed, json.dumps(failed)


def check_bazarr():
    client = bazarr_client()
    for _ in range(20):  # Bazarr connects in the background after a change
        status = client.get("/system/status")["data"]
        if status["radarr_version"] and status["sonarr_version"]:
            return
        time.sleep(3)
    raise AssertionError("no connection to Radarr or Sonarr")


def check_jellyfin():
    client = jellyfin_client()
    jellyfin_login(client)
    kinds = {library.get("CollectionType") for library in client.get("/Library/VirtualFolders")}
    missing = {"movies", "tvshows", "music"} - kinds
    assert not missing, f"missing libraries: {sorted(missing)}"


def check_seerr():
    client = seerr_client()
    assert client.get("/settings/public")["initialized"], "setup is not finished"
    for app in (RADARR, SONARR):
        servers = client.get(f"/settings/{app.name.lower()}")
        assert servers, f"{app.name} is not configured"
        keys = ("hostname", "port", "apiKey", "useSsl", "baseUrl")
        client.post(
            f"/settings/{app.name.lower()}/test",
            {key: servers[0][key] for key in keys if key in servers[0]},
        )


def check_hardlinks():
    for app in MANAGERS:
        source = Path(f"/data/torrents/{app.library}/.arr-stack-check")
        target = Path(f"{app.root_folder}/.arr-stack-check")
        try:
            source.touch()
            target.hardlink_to(source)
            assert source.samefile(target)
        finally:
            target.unlink(missing_ok=True)
            source.unlink(missing_ok=True)


def verify():
    section("Checks")
    checks = [("qBittorrent accepts the login", qbittorrent_client)]
    for app in MANAGERS:
        checks += [
            (f"{app.name} can write to its library", lambda app=app: check_root_folder(app)),
            (
                f"{app.name} → qBittorrent",
                lambda app=app: check_connections(app, "/downloadclient", 1),
            ),
        ]
    checks += [
        (
            "Prowlarr → Radarr, Sonarr, Lidarr",
            lambda: check_connections(PROWLARR, "/applications", len(MANAGERS)),
        ),
        ("Bazarr → Radarr, Sonarr", check_bazarr),
        ("Jellyfin libraries", check_jellyfin),
        ("Seerr → Jellyfin, Radarr, Sonarr", check_seerr),
        ("Hardlinks between downloads and media", check_hardlinks),
    ]
    failures = 0
    for name, check in checks:
        try:
            check()
            print(f"  \033[32m✓\033[0m {name}")
        except (ApiError, AssertionError, KeyError, OSError) as error:
            failures += 1
            print(f"  \033[31m✗\033[0m {name}: {error}")
    print(f"\n{len(checks) - failures} of {len(checks)} checks passed.")
    return 1 if failures else 0


def main():
    commands = {"configure": configure, "verify": verify}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(f"usage: stack.py <{'|'.join(commands)}>")
    try:
        sys.exit(commands[sys.argv[1]]())
    except ApiError as error:
        sys.exit(f"\n  \033[31m✗\033[0m {error}")


if __name__ == "__main__":
    main()
