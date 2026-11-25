import os
from dotenv import load_dotenv
from google import genai

# Load environment variables from .env
load_dotenv()

# Client automatically reads GEMINI_API_KEY from the environment
client = genai.Client()

response = client.models.generate_content(
    model='gemini-2.5-flash',
    contents='How does AI work? Give a very brief summary in 2 sentences.'
)

print(response.text)