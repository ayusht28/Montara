"""Start the server on this computer only. MONTARA_PORT changes the port; the address is fixed."""

import os

import uvicorn

from .app import create_app

if __name__ == "__main__":
    # The access log is off because search text would appear in it.
    uvicorn.run(
        create_app(),
        host="127.0.0.1",
        port=int(os.environ.get("MONTARA_PORT", "8000")),
        access_log=False,
        server_header=False,
    )
