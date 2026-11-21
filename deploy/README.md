# LUNA MVP on a VPS (paper only)

What runs: one service polls the public order book every few seconds, runs the paper hunt,
gates every route, applies allowed routes to a paper ledger, and writes `status.json`.
A second, read-only service serves the dashboard on 127.0.0.1.

Not included, on purpose: API keys, order placement, cancellation, withdrawal, live trading.

## Install
```
sudo useradd --system --home /opt/luna --shell /usr/sbin/nologin luna
sudo mkdir -p /opt/luna /var/lib/luna /etc/luna
sudo cp -r . /opt/luna/src            # or clone the mvp/paper-pipeline branch
sudo python3 -m venv /opt/luna/venv
sudo /opt/luna/venv/bin/pip install -e /opt/luna/src
sudo cp deploy/luna.env.example /etc/luna/luna.env && sudo chmod 600 /etc/luna/luna.env
sudo chown -R luna:luna /var/lib/luna
sudo cp deploy/luna-mvp.service deploy/luna-mvp-dashboard.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now luna-mvp luna-mvp-dashboard
```
Note: `ExecStart` runs `python -m luna.mvp` from `/opt/luna`; the package must be importable there (`pip install -e` from the source copy, or set `PYTHONPATH`).

## View the dashboard (from your laptop)
```
ssh -L 8080:127.0.0.1:8080 user@your-vps
```
Then open http://127.0.0.1:8080 locally.

## Operate
- Status: `sudo -u luna /opt/luna/venv/bin/python -m luna.mvp status`
- Kill switch (blocks every new paper trade): `sudo -u luna touch /var/lib/luna/STOP`; remove the file to clear it.
- Feed halt after repeated failures, or daily-loss halt: read the reason on the dashboard, fix the cause, then
  `sudo -u luna /opt/luna/venv/bin/python -m luna.mvp reset-halt --operator <your-name>` (EnvironmentFile must be loaded; run it under `systemd-run --wait --property=EnvironmentFile=/etc/luna/luna.env` or export the variables first).
- Logs: `journalctl -u luna-mvp -f`. Audit trail: `/var/lib/luna/audit.jsonl`. Opportunities: `/var/lib/luna/opportunities.jsonl`.

## What to look at during the test
- Gate rejections and decisions per snapshot (warm-up, quarantine, jump hold, denomination).
- Whether the feed stays live (failures, `last_error`), and the request rate.
- Paper balances over time. These are paper numbers under UNVERIFIED fee and constraints. They are not profit evidence.
