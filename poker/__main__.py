"""Launch the local game with no debugger or reloader."""

import webbrowser
from threading import Thread

from werkzeug.serving import make_server

from .web.server import HOST, create_app


def main() -> None:
    with make_server(HOST, 0, create_app(), threaded=True) as server:
        url = f"http://{HOST}:{server.server_port}/"
        print(f"Play at {url}  (Ctrl+C to stop)", flush=True)
        Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        server.serve_forever()


if __name__ == "__main__":
    main()
