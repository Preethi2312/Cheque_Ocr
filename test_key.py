import requests
import json

# --- INGA UNGA PUTHU KEY PODUNGA ---
API_KEY = "xxxxxxxxxxxxxx" 

# Namma simple model vechu test panrom
url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={API_KEY}"
headers = {'Content-Type': 'application/json'}
payload = {
    "contents": [{"parts": [{"text": "Hello, are you working?"}]}]
}

print(f"Testing Key...")

response = requests.post(url, headers=headers, json=payload)

if response.status_code == 200:
    print("\n✅ SUCCESS! Unga Key Work Aaguthu!")
    print("Reply:", response.json()['candidates'][0]['content']['parts'][0]['text'])
elif response.status_code == 429:
    print("\n❌ FAILURE: Intha Key-um 'Quota Full' (429) la iruku.")
    print("Reason: Ore Account/Project la irunthu create pannirpinga.")
else:
    print(f"\n❌ ERROR: {response.status_code}")
    print(response.text)