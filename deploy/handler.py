"""The door for AWS Lambda. Everything else is the normal app."""
from mangum import Mangum

from app.main import from_settings

handler = Mangum(from_settings(), lifespan="off")
