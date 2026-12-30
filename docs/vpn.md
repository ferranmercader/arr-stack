# VPN

## Proton VPN

This is the preconfigured provider. Port forwarding, which improves download speed and lets you seed properly, needs a paid plan.

1. Sign in at [account.protonvpn.com](https://account.protonvpn.com) and open **Downloads**, then **WireGuard configuration**.
2. Choose **Router** as the platform and enable **NAT-PMP (Port Forwarding)**. Leave **Moderate NAT** off.
3. Create the configuration and copy the value of `PrivateKey`.
4. Put it in `.env`:

   ```ini
   WIREGUARD_PRIVATE_KEY=your-key
   VPN_COUNTRIES=Spain,France,Switzerland
   ```

The server you pick on the website does not matter: Gluetun chooses one from `VPN_COUNTRIES`.

Gluetun obtains the forwarded port and passes it to qBittorrent every time it changes. There is nothing to configure in qBittorrent or on your router.

## Other providers

Any [provider that Gluetun supports with WireGuard](https://github.com/qdm12/gluetun-wiki/tree/main/setup/providers) works. For example, Mullvad:

```ini
VPN_SERVICE_PROVIDER=mullvad
WIREGUARD_PRIVATE_KEY=your-key
WIREGUARD_ADDRESSES=10.64.0.1/32
VPN_COUNTRIES=Spain
VPN_PORT_FORWARDING=off
```

Only leave `VPN_PORT_FORWARDING=on` if Gluetun supports it for your provider.

## Checking it

```bash
make vpn-check
```

It prints the public IP of your server and the one qBittorrent uses, and fails if they are the same.
