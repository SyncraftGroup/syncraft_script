# syncraft-script

A small client for Syncraft server command scripts.

```sh
git clone https://github.com/SyncraftGroup/syncraft_script.git
pip install ./syncraft_script
```

Inside a script started by `syncraft server script`, the daemon provides
`SYNCRAFT_SERVER_ID` and `SYNCRAFT_SOCKET`:

```python
from syncraft_script import Server

server = Server()
server.command("say hello")
server.command("save-all", wait_for="Saved the game", timeout=60)
```

You can also run a script manually:

```sh
SYNCRAFT_SERVER_ID=my-server \
SYNCRAFT_SOCKET=$HOME/.local/share/syncraft/daemon.sock \
python3 backup.py
```

`Transport` is intentionally separate from `Server`, so a future authenticated
remote transport can be added without changing scripts. `HttpTransport` is the
reserved extension point; it is not enabled yet.
