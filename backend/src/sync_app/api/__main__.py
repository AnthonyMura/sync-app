import argparse
import json
import os
from pathlib import Path
import socket

import uvicorn

from sync_app.api import create_app


def main():
    parser = argparse.ArgumentParser(description="Start the Sync App local service")
    parser.add_argument("--database", type=Path, required=True)
    args = parser.parse_args()
    token = os.environ.get("SYNC_APP_TOKEN", "")
    app = create_app(args.database, token)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        print(json.dumps({"port": listener.getsockname()[1]}), flush=True)
        config = uvicorn.Config(app, log_level="warning")
        uvicorn.Server(config).run(sockets=[listener])


if __name__ == "__main__":
    main()
