import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    MONGO_URI = os.environ.get("mongodb://localhost:27017/expense_tracker") 