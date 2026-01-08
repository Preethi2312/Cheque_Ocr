import google.generativeai as genai

# Unga API Key
API_KEY = "xxxxxxxxxxxxxx"  
genai.configure(api_key=API_KEY)

print("Checking available models...\n")
try:
    for m in genai.list_models():
        if 'generateContent' in m.supported_generation_methods:
            print(f"- {m.name}")
except Exception as e:
    print(f"Error: {e}")