import os
import json
import base64
import shutil
import pandas as pd
import requests
import re
import time
import fitz  # PyMuPDF
from datetime import datetime, timedelta
from difflib import get_close_matches

# ==============================
# 1. CONFIGURATION
# ==============================
API_KEY = "xxxxxxxxxxxxxx"  # <-- Unga Key

# Folders
RAW_INPUT_FOLDER = "input_cheques"       
ARCHIVE_FOLDER = "archived_originals"    
PROCESSED_FOLDER = "processed_cheques"   
OUTPUT_FOLDER = "output_reports"         

TIME_INCREMENT_MINUTES = 1
MASTER_JSON_FILE = "All_Cheque_Data.json"

# Create folders
os.makedirs(RAW_INPUT_FOLDER, exist_ok=True)
os.makedirs(ARCHIVE_FOLDER, exist_ok=True)
os.makedirs(PROCESSED_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# Valid Payees
VALID_PAYEES = [
    "OTTO CLOTHING PVT LTD",
    "OTTO FASHIONS",
    "OTTO JUNIORS",
    "OTTO ESSENTIALS",
    "CG CLOTHING",
    "CG FASHIONS",
    "YOURSELF FOR DD"
]

# Models
MODEL_LIST = [
    "gemini-1.5-flash-latest",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-flash-latest"
]

# ==============================
# 2. HELPER FUNCTIONS
# ==============================
def get_next_cheque_number():
    existing_files = os.listdir(PROCESSED_FOLDER)
    max_num = 0
    for f in existing_files:
        match = re.search(r'CHQ(\d+)', f)
        if match:
            num = int(match.group(1))
            if num > max_num:
                max_num = num
    return max_num + 1

def convert_pdf_to_image(pdf_path, output_path):
    try:
        doc = fitz.open(pdf_path)
        page = doc.load_page(0)
        pix = page.get_pixmap(dpi=300)
        pix.save(output_path)
        return True
    except Exception as e:
        print(f"❌ PDF Conversion Error: {e}")
        return False

def process_new_uploads():
    print(f"--- Step 1: Checking Input Folder ---")
    raw_files = sorted(os.listdir(RAW_INPUT_FOLDER))
    valid_files = [f for f in raw_files if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.pdf'))]

    if not valid_files:
        print("No new files found. Moving next...\n")
        return

    cheque_counter = get_next_cheque_number()
    current_time = datetime.now()
    
    print(f"Processing {len(valid_files)} files...")

    for filename in valid_files:
        old_path = os.path.join(RAW_INPUT_FOLDER, filename)
        _, ext = os.path.splitext(filename)
        
        time_str = current_time.strftime("%y-%m-%d-%H.%M")
        chq_no = f"CHQ{cheque_counter:05d}"
        
        is_pdf = ext.lower() == '.pdf'
        target_ext = '.jpg' if is_pdf else ext
        
        new_filename = f"{time_str}-{chq_no}{target_ext}"
        new_path = os.path.join(PROCESSED_FOLDER, new_filename)
        archive_path = os.path.join(ARCHIVE_FOLDER, filename)
        
        success = False
        if is_pdf:
            print(f"   Converting PDF: {filename} -> {new_filename}")
            success = convert_pdf_to_image(old_path, new_path)
        else:
            shutil.copy2(old_path, new_path)
            success = True
            
        if success:
            shutil.move(old_path, archive_path)
            cheque_counter += 1
            current_time += timedelta(minutes=TIME_INCREMENT_MINUTES)
        
    print(f"✅ Renaming & Conversion Done.\n")

# ==============================
# 3. AUTO CORRECT & API
# ==============================
def fix_company_name(extracted_name):
    if not extracted_name: return None
    clean_name = extracted_name.upper().strip()
    if clean_name in VALID_PAYEES: return clean_name
    matches = get_close_matches(clean_name, VALID_PAYEES, n=1, cutoff=0.6)
    if matches:
        corrected_name = matches[0]
        if corrected_name != clean_name:
            print(f"   🔧 Auto-Corrected: '{extracted_name}' -> '{corrected_name}'")
        return corrected_name
    return extracted_name

def get_cheque_data_with_fallback(image_path):
    try:
        with open(image_path, "rb") as image_file:
            image_data = base64.b64encode(image_file.read()).decode('utf-8')
    except Exception as e:
        return None

    prompt = """
    Analyze this cheque image and return a JSON object with these specific fields:
    1. "payee_name": Name of the person/company getting paid.
    2. "issuer_name": Name of the account holder or signer.
    3. "cheque_no": The 6 digit cheque number.
    4. "cheque_date": Date in DD-MM-YYYY format.
    5. "amount": Numerical amount.
    6. "amount_in_text": Amount in words.
    7. "bank_name": Name of the bank.
    8. "branch_name": The branch name. If not written, extract CITY from address.
    
    If a field is missing, use null. Return ONLY raw JSON.
    """

    payload = {
        "contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": "image/jpeg", "data": image_data}}]}],
        "generationConfig": {"response_mime_type": "application/json"}
    }
    headers = {'Content-Type': 'application/json'}

    for model_name in MODEL_LIST:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={API_KEY}"
        print(f"   -> Trying {model_name}...", end=" ")
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=60)
            if response.status_code == 200:
                print("Success! ✅")
                text = response.json()['candidates'][0]['content']['parts'][0]['text']
                clean_text = text.replace("```json", "").replace("```", "").strip()
                return json.loads(clean_text)
            elif response.status_code == 429:
                print(f"⚠️ Quota Full. Next...")
                continue 
            else:
                print(f"❌ Error. Next...")
                continue
        except:
            continue
    print("❌ ALL QUOTA FAILED.")
    return None

# ==============================
# 4. JSON & EXCEL MANAGER
# ==============================
def load_master_json():
    path = os.path.join(OUTPUT_FOLDER, MASTER_JSON_FILE)
    if os.path.exists(path):
        try:
            with open(path, 'r') as f: return json.load(f)
        except: return []
    return []

def save_to_master_json(new_record):
    path = os.path.join(OUTPUT_FOLDER, MASTER_JSON_FILE)
    current_data = load_master_json()
    current_data = [item for item in current_data if item.get("file_name") != new_record.get("file_name")]
    current_data.append(new_record)
    with open(path, 'w') as f: json.dump(current_data, f, indent=4)
    return current_data

# ==============================
# 5. MAIN FUNCTION
# ==============================
def main():
    # --- Step 1: Input Handling ---
    process_new_uploads()
    
    # --- Step 2: AI Processing ---
    print(f"--- Step 2: Processing Files ---")
    
    renamed_files = sorted(os.listdir(PROCESSED_FOLDER))
    if not renamed_files:
        print("❌ No files found!")
        return
    
    master_data = load_master_json()
    processed_filenames = [item.get("file_name") for item in master_data]

    for file_name in renamed_files:
        if not file_name.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
            continue

        if file_name in processed_filenames:
            continue # Skip if already done

        print(f"Processing: {file_name}")
        print("   ⏳ Waiting 30s (Quota Safety)...") 
        time.sleep(30) 
        
        file_path = os.path.join(PROCESSED_FOLDER, file_name)
        data = get_cheque_data_with_fallback(file_path)
        
        if data:
            original_name = data.get("payee_name")
            corrected_name = fix_company_name(original_name)
            data["payee_name"] = corrected_name 
            data["file_name"] = file_name
            master_data = save_to_master_json(data)
            print(f"   -> Added to {MASTER_JSON_FILE}")
        else:
            print(f"   -> Skipped {file_name} (Failed)")

    # --- Step 3: Generating Excel (HYPERLINK + BLUE FONT) ---
    print(f"\n--- Step 3: Generating Excel ---")
    
    final_data = load_master_json()
    excel_rows = []

    for item in final_data:
        fname = item.get("file_name")
        
        # 1. Create Absolute Path for Hyperlink
        abs_path = os.path.abspath(os.path.join(PROCESSED_FOLDER, fname))
        link_path = "file:///" + abs_path.replace("\\", "/")
        
        # 2. Use Excel HYPERLINK Formula
        # This makes it clickable on PC, and shows the name in Blue
        hyperlink_formula = f'=HYPERLINK("{link_path}", "{fname}")'
        
        row = {
            "Payee Name": item.get("payee_name"),
            "Issuer Name": item.get("issuer_name"),
            "Cheque No": item.get("cheque_no"),
            "Cheque Date": item.get("cheque_date"),
            "Amount": item.get("amount"),
            "Amount in Text": item.get("amount_in_text"),
            "Bank Name": item.get("bank_name"),
            "Branch Name": item.get("branch_name"),
            "File Name": hyperlink_formula # <--- Formula added back
        }
        excel_rows.append(row)

    if excel_rows:
        df = pd.DataFrame(excel_rows)
        output_path = os.path.join(OUTPUT_FOLDER, "Master_Cheque_Report.xlsx")
        
        try:
            # Using XlsxWriter to Ensure Blue Color & Width
            with pd.ExcelWriter(output_path, engine='xlsxwriter') as writer:
                df.to_excel(writer, index=False, sheet_name='Sheet1')
                
                workbook  = writer.book
                worksheet = writer.sheets['Sheet1']
                
                # Force Blue Color Format (Just in case Excel default fails)
                blue_format = workbook.add_format({'font_color': 'blue', 'underline': 1})
                
                # Apply to Column I (File Name)
                worksheet.set_column('I:I', 35, blue_format)

            print(f"✅ Success! Excel Updated.")
            print(f"   -> Hyperlinks enabled (Clickable on PC).")
            print(f"   -> Font Color Blue.")
            print(f"📂 Excel File: {output_path}")

        except Exception as e:
            print(f"\n❌ Error saving Excel: {e}")
            print("⚠️ Close the Excel file if it is open!")
    else:
        print("\n❌ No data to write.")

if __name__ == "__main__":
    main()