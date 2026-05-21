"""
Helper script to set up header and footer images for Word document generation.
Place your header.png, footer.png, and logo.png files in backend/assets/images/
"""
import os
import shutil

# Target directory
target_dir = os.path.join("backend", "assets", "images")
os.makedirs(target_dir, exist_ok=True)

print("=" * 60)
print("Header and Footer Image Setup")
print("=" * 60)
print(f"\nTarget directory: {os.path.abspath(target_dir)}")
print("\nPlease place the following images in this directory:")
print("  1. header.png - Header image (first image)")
print("  2. footer.png - Footer image (second image)")
print("  3. logo.png - R Systems logo (third image)")
print("\nAfter placing the images, the reports will automatically")
print("include headers and footers on every page.")
print("=" * 60)
