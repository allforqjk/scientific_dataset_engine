import openai
 
client = openai.OpenAI(
    api_key="sk-8F9nSuW9y5_BgSwwdiMvHQ",  
    base_url="https://llmapi.paratera.com/v1/"
)
 
response = client.chat.completions.create(
    model="Qwen3-30B-A3B-Instruct-2507",  # model to send to the proxy
    messages=[{"role": "user", "content": "Hello World"}],
)
print(response)