import os
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", ".env"))

OPENAI_API_KEY: str = os.environ["OPENAI_API_KEY"]
POE_API_KEY: str = os.environ["POE_API_KEY"]
UPLOAD_DIR: str = os.path.join(os.path.dirname(__file__), "uploads")
DATABASE_URL: str = f"sqlite:///{os.path.join(os.path.dirname(__file__), 'inpainting.db')}"
