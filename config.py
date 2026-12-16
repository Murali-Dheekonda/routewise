import os
from dotenv import load_dotenv

load_dotenv()
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
OPENAI_KEY = os.getenv('OPENAI_API_KEY', '')
ANTHROPIC_KEY = os.getenv('ANTHROPIC_API_KEY', '')
OLLAMA_URL = os.getenv('OLLAMA_URL', 'http://localhost:11434')

TEAMS = {
    'key-research': {'name': 'research', 'rpm': 30, 'daily_budget_usd': 1.00},
    'key-support': {'name': 'support', 'rpm': 10, 'daily_budget_usd': 0.25},
}
