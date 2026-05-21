"""
Script to copy header, footer, and logo images to the correct location.
Usage: python copy_images.py <header_path> <footer_path> <logo_path>

Example:
    python copy_images.py "C:\Users\YourName\Desktop\header.png" "C:\Users\YourName\Desktop\footer.png" "C:\Users\YourName\Desktop\logo.png"
"""
import sys
import os
import shutil

target_dir = os.path.join("backend", "assets", "images")
os.makedirs(target_dir, exist_ok=True)

print("=" * 70)
print("Copying Header, Footer, and Logo Images")
print("=" * 70)

if len(sys.argv) == 4:
    header_src = sys.argv[1]
    footer_src = sys.argv[2]
    logo_src = sys.argv[3]
    
    images_to_copy = [
        ("header.png", header_src),
        ("footer.png", footer_src),
        ("logo.png", logo_src)
    ]
    
    success_count = 0
    for target_name, source_path in images_to_copy:
        try:
            if not os.path.exists(source_path):
                print(f"[ERROR] Source file not found: {source_path}")
                continue
            
            target_path = os.path.join(target_dir, target_name)
            shutil.copy2(source_path, target_path)
            print(f"[OK] Copied {target_name}")
            print(f"     From: {source_path}")
            print(f"     To:   {os.path.abspath(target_path)}")
            success_count += 1
        except Exception as e:
            print(f"[ERROR] Failed to copy {target_name}: {e}")
    
    print("=" * 70)
    if success_count == 3:
        print("[SUCCESS] All images copied successfully!")
        print("Headers and footers will now appear in generated reports.")
    else:
        print(f"[WARNING] Only {success_count}/3 images were copied successfully.")
    print("=" * 70)
    
else:
    print("\nUsage: python copy_images.py <header_path> <footer_path> <logo_path>")
    print("\nExample:")
    print('  python copy_images.py "C:\\Users\\YourName\\Desktop\\header.png" "C:\\Users\\YourName\\Desktop\\footer.png" "C:\\Users\\YourName\\Desktop\\logo.png"')
    print(f"\nTarget directory: {os.path.abspath(target_dir)}")
    print("\nAlternatively, manually copy your images to:")
    print(f"  {os.path.abspath(os.path.join(target_dir, 'header.png'))}")
    print(f"  {os.path.abspath(os.path.join(target_dir, 'footer.png'))}")
    print(f"  {os.path.abspath(os.path.join(target_dir, 'logo.png'))}")
    print("=" * 70)
