"""Supervisor daemon entrypoint script.

Allows running with:
    python -m supervisor.main
or:
    uvicorn supervisor.main:supervisor_app --port 8001 --reload
"""

import uvicorn
from supervisor.app.main import supervisor_app

app = supervisor_app

if __name__ == "__main__":
    uvicorn.run("supervisor.main:supervisor_app", host="0.0.0.0", port=8001, reload=True)

