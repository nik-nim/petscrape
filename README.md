# WooCommerce Auto-Importer Pro V2 🛒🐾

An Enterprise-grade desktop application built with Python to completely automate e-commerce data entry. It scrapes product data, images, variations, and prices from leading pet supply Shopify stores and formats them into a perfectly structured CSV ready for WooCommerce importation.

**Developed by:** Nikhil Nim  
**Status:** Production Ready (Proprietary)

## 🌟 Key Features

* **Multi-Domain Scraping:** Seamlessly searches top pet stores (Supertails, HeadsUpForTails, Petsy, etc.) via hidden JSON endpoints to bypass anti-bot HTML scraping.
* **Automated Variation Handling:** Intelligently detects if a product has multiple sizes/flavors and automatically builds complex WooCommerce Parent/Child CSV rows.
* **Smart Auto-Categorizer:** A keyword-driven "brain" that reads product names/tags and accurately assigns them to specific taxonomy (e.g., `DOG > Wet Food`, `FISH & AQUATICS > Food`).
* **WebP to JPG Conversion:** Automatically converts modern `.webp` images to standard high-quality `.jpg` to prevent WordPress upload security errors.
* **Thread-Safe Modern GUI:** Built with `CustomTkinter` for a sleek dark-mode interface, featuring an emergency stop protocol to prevent data loss.
* **Dynamic Settings:** Generates a local `settings.json` file allowing non-technical users to add new target websites and category rules without touching the codebase.

## 🛠️ Technology Stack

* **Language:** Python 3.10+
* **UI Framework:** CustomTkinter (Thread-safe background processing)
* **Data Manipulation:** Pandas
* **Networking:** Requests
* **Image Processing:** Pillow (PIL)
* **Executable Packager:** PyInstaller

## 🚀 How to Build the Executable

To turn the Python scripts into a standalone `.exe` for Windows:

1. Clone the repository to your local machine.
2. Install the required dependencies:
   ```cmd
   pip install customtkinter pandas requests pillow pyinstaller