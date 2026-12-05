from portkey_ai import Portkey

portkey = Portkey(
  api_key = "sk*****Irk"
)

response = portkey.chat.completions.create(
    model = "@GCP-VertexAI-Prod/gemini-2.5-flash",
    messages = [
      {"role": "system", "content": "you are a joker, make me laugh"},
      {"role": "user", "content": "Tell me a joke"}
    ],
    max_tokens = 512
)

print(response.choices[0].message.content)