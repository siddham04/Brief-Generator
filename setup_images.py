"""
Helper script to set up header, footer, and logo images.
This script will help you copy your images to the correct location.
"""
import os
import shutil
import sys

# Target directory
target_dir = os.path.join("backend", "assets", "images")
os.makedirs(target_dir, exist_ok=True)

print("=" * 70)
print("Header and Footer Image Setup")
print("=" * 70)
print(f"\nTarget directory: {os.path.abspath(target_dir)}")
print("\nTo add header/footer to your reports, place these 3 images:")
print(f"\n  1. Copy your HEADER image to: {os.path.join(target_dir, 'header.png')}")
print(f"  2. Copy your FOOTER image to: {os.path.join(target_dir, 'footer.png')}")
print(f"  3. Copy your LOGO image to: {os.path.join(target_dir, 'logo.png')}")
print("\n" + "=" * 70)

# Check if images already exist
existing = []
missing = []
for img_name in ["header.png", "footer.png", "logo.png"]:
    img_path = os.path.join(target_dir, img_name)
    if os.path.exists(img_path):
        existing.append(img_name)
    else:
        missing.append(img_name)

if existing:
    print(f"\n[OK] Found existing images: {', '.join(existing)}")
if missing:
    print(f"\n[!] Missing images: {', '.join(missing)}")
    print("\nPlease copy your images to the target directory listed above.")
else:
    print("\n[OK] All images are in place! Headers and footers will be added to reports.")

print("=" * 70)
