import os
import re
import time
import requests
import pandas as pd
import json
import io
from datetime import datetime
from PIL import Image

OUTPUT_FOLDER = "product_images"
SETTINGS_FILE = "settings.json"

# UPDATED: Expanded Domain List (Shopify Compatible Sites)
DEFAULT_SETTINGS = {
    "SEARCH_DOMAINS": [
        "supertails.com",
        "headsupfortails.com",
        "animeal.in",
        "petsy.online",
        "charwaha.com",
        "whiskeepetzone.com",
        "glenandspetstore.com",
        "petindiaonline.com",
        "pawfaction.com",
        "zigly.com",
        "shakehands.co.in",
        "sspetclinic.com"
    ],
    "BRAND_RULES": {
        "me-o, meo": "Me-O",
        "cuties catz, cuties": "Cuties Catz",
        "pedigree": "Pedigree",
        "royal canin": "Royal Canin",
        "whiskas": "Whiskas",
        "drools": "Drools",
        "farmina, nd, n&d": "Farmina N&D",
        "himalaya": "Himalaya",
        "kong": "KONG",
        "tetra": "Tetra"
    },
    "CATEGORY_RULES": {
        "toy, plush, teaser, squeaky, ball, rope, chew toy": "ACCESSORIES > Toys",
        "shampoo, conditioner, brush, comb, tick, flea, grooming": "GROOMING & HEALTH",
        "fish, aquarium, flakes, pellets, turtle": "FISH & AQUATICS > Food",
        "creamy, cat treat, lickable, churu": "CAT > Treats",
        "dog treat, bone, jerky, dental stick, chew": "DOG > Treats",
        "cat pouch, wet cat, cat jelly, cat gravy, cat can": "CAT > Wet Food",
        "dog pouch, wet dog, dog gravy, dog can": "DOG > Wet Food",
        "dry cat, cat kibble, adult cat, kitten food": "CAT > Dry Food",
        "dry dog, dog kibble, adult dog, puppy food": "DOG > Dry Food",
        "litter, sand, scoop, tray, deodorizer": "CAT > Litter & Accessories",
        "collar, leash, harness": "ACCESSORIES > Collars & Leashes",
        "bed, mat, blanket": "ACCESSORIES > Beds & Mats",
        "cat": "CAT > Uncategorized",
        "dog": "DOG > Uncategorized"
    }
}

if not os.path.exists(OUTPUT_FOLDER):
    os.makedirs(OUTPUT_FOLDER)

def load_settings():
    if not os.path.exists(SETTINGS_FILE):
        with open(SETTINGS_FILE, 'w') as f:
            json.dump(DEFAULT_SETTINGS, f, indent=4)
        return DEFAULT_SETTINGS
    else:
        with open(SETTINGS_FILE, 'r') as f:
            return json.load(f)

def clean_filename(name):
    return re.sub(r'[\\/*?:"<>|]', "", name).strip()

def generate_sku(name):
    clean_name = re.sub(r'[^A-Za-z0-9 ]', '', name).strip().upper()
    sku = clean_name.replace(' ', '-')[:15]
    return sku[:-1] if sku.endswith('-') else sku

def auto_categorize(product_name, scraped_tags, scraped_vendor, settings):
    text_to_check = f"{product_name} {scraped_tags} {scraped_vendor}".lower()
    
    brand = scraped_vendor if scraped_vendor else ""
    for keywords, brand_name in settings.get("BRAND_RULES", {}).items():
        if any(word.strip() in text_to_check for word in keywords.split(',')):
            brand = brand_name
            break
            
    category = "CAT > Uncategorized"
    for keywords, cat_name in settings.get("CATEGORY_RULES", {}).items():
        if any(word.strip() in text_to_check for word in keywords.split(',')):
            category = cat_name
            break
            
    return brand, category

def download_image(url, save_path):
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            img = Image.open(io.BytesIO(response.content))
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            img.save(save_path, "JPEG", quality=90)
            return True
    except Exception:
        pass
    return False

def scrape_product_data(domain, query):
    search_url = f"https://{domain}/search/suggest.json"
    params = {"q": query, "resources[type]": "product", "resources[limit]": 1}
    headers = {"User-Agent": "Mozilla/5.0"}
    
    try:
        res = requests.get(search_url, params=params, headers=headers, timeout=5) # Reduced timeout so it skips non-Shopify sites faster
        if res.status_code == 200:
            products = res.json().get('resources', {}).get('results', {}).get('products', [])
            if products:
                product_path = products[0].get('url', '').split('?')[0] 
                full_url = f"https://{domain}{product_path}.json"
                prod_res = requests.get(full_url, headers=headers, timeout=5)
                
                if prod_res.status_code == 200:
                    data = prod_res.json().get('product', {})
                    scraped_data = {
                        "title": data.get("title", ""),
                        "description": data.get("body_html", ""),
                        "vendor": data.get("vendor", ""),
                        "tags": ", ".join(data.get("tags", [])),
                        "images": [],
                        "variants": data.get("variants", []), 
                        "options": data.get("options", [])    
                    }
                    
                    for img in data.get("images", []):
                        src = img.get("src")
                        if src:
                            scraped_data["images"].append("https:" + src if src.startswith("//") else src)
                            
                    return scraped_data
    except Exception:
        pass
    return None

def create_base_row(woo_columns):
    return {col: "" for col in woo_columns}

# NEW: Added 'forced_category' parameter
def main(target_products, template_csv_path, stop_event=None, forced_category=""):
    settings = load_settings()
    search_domains = settings.get("SEARCH_DOMAINS", DEFAULT_SETTINGS["SEARCH_DOMAINS"])
    
    print(f"[System] Settings loaded. Searching across {len(search_domains)} websites.")
    try:
        template_df = pd.read_csv(template_csv_path, nrows=0)
        woo_columns = template_df.columns.tolist()
    except Exception as e:
        print(f"[!] Error reading template CSV: {e}")
        return

    print(f"[System] Found {len(target_products)} products to process.\n" + "-"*40)
    final_csv_rows = []

    for name in target_products:
        if stop_event and stop_event.is_set():
            print("\n[!] EMERGENCY STOP TRIGGERED. HALTING SCRAPER...")
            break

        generated_parent_sku = generate_sku(name)
        search_query = name.replace("Flavor", "").replace("-", " ")
        
        print(f"Scraping: {name}")
        
        product_data = None
        for domain in search_domains:
            product_data = scrape_product_data(domain, search_query)
            if product_data:
                break 
        
        if not product_data or not product_data['variants']:
            row = create_base_row(woo_columns)
            if 'Type' in row: row['Type'] = 'simple'
            if 'SKU' in row: row['SKU'] = generated_parent_sku
            if 'Name' in row: row['Name'] = name
            if 'Published' in row: row['Published'] = 1
            if 'Visibility in catalog' in row: row['Visibility in catalog'] = 'visible'
            
            # Apply Forced Category even if empty!
            if forced_category and 'Categories' in row:
                row['Categories'] = forced_category

            final_csv_rows.append(row)
            print("  -> No data found, saved as empty Simple product.")
            continue

        variants = product_data['variants']
        options = product_data['options']
        
        local_image_filenames = []
        safe_sku = clean_filename(generated_parent_sku) 
        if product_data['images']:
            for i, img_url in enumerate(product_data['images']):
                img_name = f"{safe_sku}-{i+1}.jpg"
                save_path = os.path.join(OUTPUT_FOLDER, img_name)
                if not os.path.exists(save_path):
                    download_image(img_url, save_path)
                local_image_filenames.append(img_name)
        images_string = ", ".join(local_image_filenames)

        title = product_data['title'] if product_data['title'] else name
        desc = product_data['description'] if product_data['description'] else ""
        clean_text = re.sub(r'<[^>]+>', ' ', desc).strip()
        clean_text = re.sub(r'\s+', ' ', clean_text)
        short_desc = clean_text[:147] + "..." if len(clean_text) > 150 else clean_text
        
        # Calculate Brand and Category
        auto_brand, auto_cat = auto_categorize(name, product_data['tags'], product_data['vendor'], settings)
        
        # OVERRIDE CATEGORY LOGIC
        final_category = forced_category if forced_category else auto_cat

        if len(variants) == 1:
            row = create_base_row(woo_columns)
            v = variants[0]
            if 'Type' in row: row['Type'] = 'simple'
            if 'SKU' in row: row['SKU'] = v.get('sku') or generated_parent_sku
            if 'Name' in row: row['Name'] = title
            if 'Description' in row: row['Description'] = desc
            if 'Short description' in row: row['Short description'] = short_desc
            if 'Brands' in row: row['Brands'] = auto_brand
            if 'Categories' in row: row['Categories'] = final_category
            if 'Images' in row: row['Images'] = images_string
            if 'Published' in row: row['Published'] = 1
            if 'Visibility in catalog' in row: row['Visibility in catalog'] = 'visible'
            
            if options and len(options) > 0 and options[0].get("name") != "Title":
                if 'Attribute 1 name' in row: row['Attribute 1 name'] = options[0].get("name")
                if 'Attribute 1 value(s)' in row: row['Attribute 1 value(s)'] = v.get("title")
                if 'Attribute 1 visible' in row: row['Attribute 1 visible'] = 1
                if 'Attribute 1 global' in row: row['Attribute 1 global'] = 1

            sale = v.get("price", "")
            mrp = v.get("compare_at_price", "")
            if mrp and sale and float(mrp) > float(sale):
                if 'Regular price' in row: row['Regular price'] = mrp
                if 'Sale price' in row: row['Sale price'] = sale
            else:
                if 'Regular price' in row: row['Regular price'] = sale

            final_csv_rows.append(row)
            print("  -> Saved as Simple Product.")

        else:
            parent_row = create_base_row(woo_columns)
            if 'Type' in parent_row: parent_row['Type'] = 'variable'
            if 'SKU' in parent_row: parent_row['SKU'] = generated_parent_sku
            if 'Name' in parent_row: parent_row['Name'] = title
            if 'Description' in parent_row: parent_row['Description'] = desc
            if 'Short description' in parent_row: parent_row['Short description'] = short_desc
            if 'Brands' in parent_row: parent_row['Brands'] = auto_brand
            if 'Categories' in parent_row: parent_row['Categories'] = final_category
            if 'Images' in parent_row: parent_row['Images'] = images_string
            if 'Published' in parent_row: parent_row['Published'] = 1
            if 'Visibility in catalog' in parent_row: parent_row['Visibility in catalog'] = 'visible'
            
            if options and len(options) > 0 and options[0].get("name") != "Title":
                attr_name = options[0].get("name")
                attr_values = ", ".join(options[0].get("values", []))
                if 'Attribute 1 name' in parent_row: parent_row['Attribute 1 name'] = attr_name
                if 'Attribute 1 value(s)' in parent_row: parent_row['Attribute 1 value(s)'] = attr_values
                if 'Attribute 1 visible' in parent_row: parent_row['Attribute 1 visible'] = 1
                if 'Attribute 1 global' in parent_row: parent_row['Attribute 1 global'] = 1
            
            final_csv_rows.append(parent_row)

            for v in variants:
                child_row = create_base_row(woo_columns)
                if 'Type' in child_row: child_row['Type'] = 'variation'
                if 'Parent' in child_row: child_row['Parent'] = generated_parent_sku
                if 'SKU' in child_row: child_row['SKU'] = v.get('sku') or f"{generated_parent_sku}-{v.get('id')}"
                if 'Name' in child_row: child_row['Name'] = f"{title} - {v.get('title')}"
                if 'Published' in child_row: child_row['Published'] = 1
                if 'Visibility in catalog' in child_row: child_row['Visibility in catalog'] = 'visible'
                
                sale = v.get("price", "")
                mrp = v.get("compare_at_price", "")
                if mrp and sale and float(mrp) > float(sale):
                    if 'Regular price' in child_row: child_row['Regular price'] = mrp
                    if 'Sale price' in child_row: child_row['Sale price'] = sale
                else:
                    if 'Regular price' in child_row: child_row['Regular price'] = sale

                if options and len(options) > 0 and options[0].get("name") != "Title":
                    if 'Attribute 1 name' in child_row: child_row['Attribute 1 name'] = options[0].get("name")
                    if 'Attribute 1 value(s)' in child_row: child_row['Attribute 1 value(s)'] = v.get("title")
                    if 'Attribute 1 global' in child_row: child_row['Attribute 1 global'] = 1

                final_csv_rows.append(child_row)
            print(f"  -> Saved as Variable Product ({len(variants)} variations).")

        time.sleep(1) 

    if final_csv_rows:
        df = pd.DataFrame(final_csv_rows, columns=woo_columns)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_csv_name = f"import_{timestamp}.csv"
        df.to_csv(unique_csv_name, index=False)
        
        print("\n" + "="*40)
        print(" ✅ PIPELINE COMPLETED / SAVED")
        print(f" File saved as: {unique_csv_name}")
        print("="*40)
    else:
        print("\n[!] Pipeline stopped before any products were processed.")