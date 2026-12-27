"""The real app plus the studio page. A clean copy for every start. Nobody presses "Start" in the film, so no AI is asked."""
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))

import uvicorn
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles

from app.main import create_app

app = create_app(f"sqlite:///{Path(tempfile.mkdtemp(prefix='footnote-film-'), 'film.db').as_posix()}", has_ai=True, has_search=True)
app.router.routes.insert(0, Mount("/studio", StaticFiles(directory=HERE, html=True)))
uvicorn.run(app, host="127.0.0.1", port=8012, log_level="warning")
