import argparse
import json
import os
from pathlib import Path
import socket

import uvicorn

from sync_app.api import create_app
from sync_app.storage.service_lock import exclusive_service


def main():
    parser = argparse.ArgumentParser(description="Start the Sync App local service")
    parser.add_argument("--database", type=Path, required=True)
    args = parser.parse_args()
    token = os.environ.get("SYNC_APP_TOKEN", "")
    with exclusive_service(args.database):
        app = create_app(args.database, token, recover_interrupted=True)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            print(json.dumps({"port": listener.getsockname()[1]}), flush=True)
            config = uvicorn.Config(app, log_level="warning")
            uvicorn.Server(config).run(sockets=[listener])


if __name__ == "__main__":
    main()
