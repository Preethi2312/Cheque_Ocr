import requests
import json

# Unga API Key inga podunga
API_KEY = "xxxxxxxxxxxxxx"

url = f"https://generativelanguage.googleapis.com/v1beta/models?key={API_KEY}"

try:
    response = requests.get(url)
    if response.status_code == 200:
        models = response.json().get('models', [])
        print("\nAvailable Models (Choose one of these):")
        print("---------------------------------------")
        found_any = False
        for m in models:
            # Namaku 'generateContent' support panra models matum pothum
            if "generateContent" in m.get("supportedGenerationMethods", []):
                print(f"- {m['name']}")
                found_any = True
        
        if not found_any:
            print("No suitable models found. Check your API key permissions.")
    else:
        print(f"Error: {response.status_code} - {response.text}")

except Exception as e:
    print(f"Connection failed: {e}")