from dotenv import load_dotenv
from google import genai

load_dotenv()

client = genai.Client()

try:
    response = client.models.generate_content(
        model="gemini-3.5-flash",
        contents="Reply with exactly: Gemini API is working!"
    )

    print("Gemini response:")
    print(response.text)

except Exception as error:
    print("Gemini API request failed.")
    print(f"Error: {error}")
