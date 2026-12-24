import uvicorn
from .config import Settings

settings = Settings.from_env()
uvicorn.run("fb_publisher.server:app", host=settings.host, port=settings.port)
