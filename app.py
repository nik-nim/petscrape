import customtkinter as ctk
from customtkinter import filedialog
import threading
import sys
import os
import io

import master_auto_importer

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class ScraperApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("WooCommerce Scraper Pro V2.1")
        self.geometry("650x700") # Made taller to fit the new box
        
        self.template_file = None
        self.stop_event = threading.Event() 
        
        self.title_label = ctk.CTkLabel(self, text="WooCommerce Auto-Importer", font=ctk.CTkFont(size=24, weight="bold"))
        self.title_label.pack(pady=(20, 10))
        
        self.lbl_prod = ctk.CTkLabel(self, text="1. Paste Product Names (One per line):", font=ctk.CTkFont(weight="bold"))
        self.lbl_prod.pack(pady=(5, 0))
        
        self.prod_textbox = ctk.CTkTextbox(self, width=550, height=120, corner_radius=5)
        self.prod_textbox.pack(pady=(5, 10))

        # --- NEW: FORCE CATEGORY BOX ---
        self.lbl_cat = ctk.CTkLabel(self, text="2. Force Category (Optional - Leave blank for Auto):", font=ctk.CTkFont(weight="bold"))
        self.lbl_cat.pack(pady=(5, 0))
        
        self.cat_entry = ctk.CTkEntry(self, width=550, placeholder_text="e.g., DOG > Dog Food")
        self.cat_entry.pack(pady=(5, 15))

        self.btn_temp = ctk.CTkButton(self, text="3. Select WooCommerce Template (.csv)", command=self.pick_template)
        self.btn_temp.pack(pady=(0, 0))
        self.lbl_temp = ctk.CTkLabel(self, text="No file selected", text_color="gray")
        self.lbl_temp.pack(pady=(5, 15))

        self.button_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.button_frame.pack(pady=5)

        self.start_button = ctk.CTkButton(self.button_frame, text="Start Scraping", height=45, width=200, font=ctk.CTkFont(size=15, weight="bold"), command=self.start_scraping_thread)
        self.start_button.pack(side="left", padx=10)

        self.stop_button = ctk.CTkButton(self.button_frame, text="Stop / Save", height=45, width=150, fg_color="#C62828", hover_color="#b71c1c", font=ctk.CTkFont(size=15, weight="bold"), command=self.trigger_stop, state="disabled")
        self.stop_button.pack(side="left", padx=10)

        self.console = ctk.CTkTextbox(self, width=550, height=150, corner_radius=10)
        self.console.pack(pady=15)
        self.console.insert("0.0", "System Ready.\n")
        self.console.configure(state="disabled")

        self.footer_label = ctk.CTkLabel(
            self, 
            text="Developed by Nikhil Nim", 
            font=ctk.CTkFont(size=12, slant="italic"), 
            text_color="gray"
        )
        self.footer_label.pack(side="bottom", pady=10)

    def pick_template(self):
        filepath = filedialog.askopenfilename(title="Select WooCommerce Template", filetypes=[("CSV Files", "*.csv")])
        if filepath:
            self.template_file = filepath
            self.lbl_temp.configure(text=os.path.basename(filepath), text_color="#00FF00")

    def log_message_safe(self, message):
        self.after(0, self._insert_log, message)

    def _insert_log(self, message):
        self.console.configure(state="normal")
        self.console.insert("end", message + "\n")
        self.console.see("end") 
        self.console.configure(state="disabled")

    def trigger_stop(self):
        self.log_message_safe("\n[System] STOP SIGNAL SENT. Finishing current product...")
        self.stop_button.configure(state="disabled", text="Stopping...")
        self.stop_event.set()

    def start_scraping_thread(self):
        raw_text = self.prod_textbox.get("1.0", "end-1c")
        products_list = [p.strip() for p in raw_text.split('\n') if p.strip()]
        
        # Grab the Forced Category
        forced_cat = self.cat_entry.get().strip()

        if len(products_list) == 0:
            self.log_message_safe("[!] Error: Please paste at least one product name.")
            return
            
        if not self.template_file:
            self.log_message_safe("[!] Error: Please select your template CSV.")
            return

        self.stop_event.clear() 
        self.start_button.configure(state="disabled", text="Running...")
        self.stop_button.configure(state="normal", text="Stop / Save")
        self.btn_temp.configure(state="disabled")
        self.prod_textbox.configure(state="disabled")
        self.cat_entry.configure(state="disabled") # Disable entry while running
        
        if forced_cat:
            self.log_message_safe(f"\n--- OVERRIDE ACTIVE: All items forced to '{forced_cat}' ---")
            
        self.log_message_safe(f"\n--- PIPELINE STARTED ({len(products_list)} products) ---")
        
        # Pass the forced_cat to the thread!
        thread = threading.Thread(target=self.run_scraper, args=(products_list, forced_cat))
        thread.start()

    def run_scraper(self, products_list, forced_cat):
        old_stdout = sys.stdout
        sys.stdout = OutputRedirector(self.log_message_safe)

        try:
            # Pass all arguments to the engine
            master_auto_importer.main(products_list, self.template_file, self.stop_event, forced_cat)
        except Exception as e:
            print(f"\n[!] AN ERROR OCCURRED: {e}")
        finally:
            sys.stdout = old_stdout
            self.after(0, self.restore_ui)

    def restore_ui(self):
        self.start_button.configure(state="normal", text="Start Scraping")
        self.stop_button.configure(state="disabled", text="Stop / Save")
        self.btn_temp.configure(state="normal")
        self.prod_textbox.configure(state="normal")
        self.cat_entry.configure(state="normal")
        self.log_message_safe("\n--- PROCESS FINALIZED ---")

class OutputRedirector(io.StringIO):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback
    def write(self, string):
        if string.strip():
            self.callback(string.strip())

if __name__ == "__main__":
    app = ScraperApp()
    app.mainloop()