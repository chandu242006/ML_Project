"""
=============================================================================
CHECK_DATASET.PY — Dataset Inspection Script
=============================================================================
Project : Biometric Verification Through Handwritten Documents
Purpose : Scan the entire dataset, count images, detect corrupted files,
          and print a complete report.
Author  : Student
Date    : 2026-08-21
=============================================================================

HOW THIS SCRIPT WORKS:
1. It walks through every folder inside the dataset directory.
2. It finds all image files (JPG, JPEG, PNG).
3. It tries to open each image with Pillow to check if it's corrupted.
4. It collects statistics: total images, images per folder, image sizes, etc.
5. It prints a detailed report.

USAGE:
    python scripts/check_dataset.py
=============================================================================
"""

# =====================================================================
# IMPORTS — Libraries we need
# =====================================================================

import os                  # For walking through folders and file paths
from pathlib import Path   # A modern, cleaner way to handle file paths
from PIL import Image      # Pillow — for opening and inspecting images
from collections import defaultdict  # A special dictionary that auto-creates entries

# =====================================================================
# CONFIGURATION — Set your dataset path here
# =====================================================================

# This is the path to the folder that CONTAINS the person subfolders.
# In your case: data/done/A, data/done/AA, etc.
# So we point to "data/done" — the parent of all person folders.

DATASET_PATH = r"C:\Users\CHANDRA SEKHAR\OneDrive\Documents\MY_SUBJECTS\ML\data\done"

# What image file extensions to look for (lowercase)
VALID_EXTENSIONS = {".jpg", ".jpeg", ".png"}

# =====================================================================
# MAIN FUNCTION — Scan the dataset
# =====================================================================

def scan_dataset(dataset_path):
    """
    Recursively scan the dataset directory and collect information
    about every image found.
    
    Returns a dictionary with all the collected statistics.
    """
    
    # Convert the path string to a Path object for easier handling
    dataset_dir = Path(dataset_path)
    
    # ------------------------------------------------------------------
    # Check if the dataset path actually exists
    # ------------------------------------------------------------------
    if not dataset_dir.exists():
        print("[ERROR] Dataset path does not exist!")
        print(f"   Path: {dataset_dir}")
        print(f"   Please check the DATASET_PATH variable in this script.")
        return None
    
    if not dataset_dir.is_dir():
        print("[ERROR] Dataset path is not a directory!")
        print(f"   Path: {dataset_dir}")
        return None
    
    print("=" * 70)
    print("   DATASET INSPECTION REPORT")
    print("=" * 70)
    print(f"\n[PATH] Dataset path: {dataset_dir}")
    print(f"   Scanning...\n")
    
    # ------------------------------------------------------------------
    # Data structures to collect statistics
    # ------------------------------------------------------------------
    
    # Dictionary: folder_name -> list of image file paths
    folder_images = defaultdict(list)
    
    # List of all image paths found
    all_images = []
    
    # List of corrupted images
    corrupted_images = []
    
    # List of non-image files found
    non_image_files = []
    
    # Dictionary to count file extensions
    extension_counts = defaultdict(int)
    
    # List to store image dimensions (width, height) for statistics
    image_dimensions = []
    
    # List to store image file sizes in bytes
    image_file_sizes = []
    
    # ------------------------------------------------------------------
    # STEP 1: Walk through every folder and file recursively
    # ------------------------------------------------------------------
    # os.walk() visits every folder in the directory tree.
    # For each folder, it gives us:
    #   - dirpath:  the current folder's full path
    #   - dirnames: list of subfolder names in that folder
    #   - filenames: list of file names in that folder
    # ------------------------------------------------------------------
    
    all_folders = []  # Track all folders we visit
    
    for dirpath, dirnames, filenames in os.walk(dataset_dir):
        
        current_folder = Path(dirpath)
        all_folders.append(current_folder)
        
        for filename in filenames:
            
            # Build the full path to this file
            file_path = current_folder / filename
            
            # Get the file extension in lowercase
            extension = file_path.suffix.lower()
            
            # Count this extension
            extension_counts[extension] += 1
            
            # Check if this file is an image we care about
            if extension in VALID_EXTENSIONS:
                
                # Determine the "label" — which person this image belongs to.
                # The label is the PARENT FOLDER name.
                # For example: data/done/A/page_1.jpg -> label is "A"
                #              data/done/AA/page_2.jpg -> label is "AA"
                label = current_folder.name
                
                # Add this image to our tracking structures
                all_images.append(file_path)
                folder_images[label].append(file_path)
                
                # Get the file size in bytes
                file_size = file_path.stat().st_size
                image_file_sizes.append(file_size)
                
                # ----------------------------------------------------------
                # STEP 2: Try to open the image to check if it's corrupted
                # ----------------------------------------------------------
                try:
                    # Open the image with Pillow
                    with Image.open(file_path) as img:
                        
                        # Force Pillow to actually read the entire file.
                        # Without this, Pillow only reads the header,
                        # and a file with a valid header but corrupted
                        # data would not be detected.
                        img.verify()
                    
                    # If we get here, the image is valid.
                    # Re-open to get dimensions (verify() closes the image)
                    with Image.open(file_path) as img:
                        width, height = img.size
                        image_dimensions.append((width, height))
                        
                except Exception as e:
                    # If opening/verifying fails, the image is corrupted
                    corrupted_images.append((file_path, str(e)))
                    
            else:
                # This file is not an image — track it
                if filename != "Thumbs.db" and not filename.startswith("."):
                    non_image_files.append(file_path)
    
    # ------------------------------------------------------------------
    # STEP 3: Print the report
    # ------------------------------------------------------------------
    
    # --- Overall Statistics ---
    print("-" * 70)
    print("[STATS] OVERALL STATISTICS")
    print("-" * 70)
    print(f"   Total folders scanned     : {len(all_folders)}")
    print(f"   Total person folders       : {len(folder_images)}")
    print(f"   Total images found         : {len(all_images)}")
    print(f"   Corrupted images           : {len(corrupted_images)}")
    print(f"   Non-image files found      : {len(non_image_files)}")
    
    # --- File Extension Breakdown ---
    print(f"\n{'~' * 70}")
    print("[FILES] FILE EXTENSIONS FOUND")
    print(f"{'~' * 70}")
    for ext, count in sorted(extension_counts.items()):
        print(f"   {ext:>10s} : {count} files")
    
    # --- Images Per Folder ---
    print(f"\n{'~' * 70}")
    print("[PERSONS] IMAGES PER PERSON FOLDER")
    print(f"{'~' * 70}")
    print(f"   {'Folder':<15s} {'Images':>8s}")
    print(f"   {'------':<15s} {'------':>8s}")
    
    images_per_folder_counts = []
    for folder_name in sorted(folder_images.keys()):
        count = len(folder_images[folder_name])
        images_per_folder_counts.append(count)
        print(f"   {folder_name:<15s} {count:>8d}")
    
    # --- Summary of images per folder ---
    if images_per_folder_counts:
        min_count = min(images_per_folder_counts)
        max_count = max(images_per_folder_counts)
        avg_count = sum(images_per_folder_counts) / len(images_per_folder_counts)
        print(f"\n   Min images in a folder : {min_count}")
        print(f"   Max images in a folder : {max_count}")
        print(f"   Avg images per folder  : {avg_count:.1f}")
    
    # --- Image Dimensions ---
    if image_dimensions:
        print(f"\n{'~' * 70}")
        print("[SIZE] IMAGE DIMENSIONS")
        print(f"{'~' * 70}")
        widths = [d[0] for d in image_dimensions]
        heights = [d[1] for d in image_dimensions]
        print(f"   Width  -- Min: {min(widths)}, Max: {max(widths)}, Avg: {sum(widths)/len(widths):.0f}")
        print(f"   Height -- Min: {min(heights)}, Max: {max(heights)}, Avg: {sum(heights)/len(heights):.0f}")
        
        # Check if all images have the same size
        unique_dims = set(image_dimensions)
        if len(unique_dims) == 1:
            print(f"   [OK] All images have the SAME dimensions: {unique_dims.pop()}")
        else:
            print(f"   [NOTE] Images have {len(unique_dims)} DIFFERENT dimensions.")
            print(f"          Resizing will be needed before passing to AlexNet/VGG16.")
    
    # --- Image File Sizes ---
    if image_file_sizes:
        print(f"\n{'~' * 70}")
        print("[DISK] IMAGE FILE SIZES")
        print(f"{'~' * 70}")
        min_size = min(image_file_sizes) / 1024  # Convert to KB
        max_size = max(image_file_sizes) / 1024
        avg_size = sum(image_file_sizes) / len(image_file_sizes) / 1024
        total_size = sum(image_file_sizes) / (1024 * 1024)  # Convert to MB
        print(f"   Smallest image : {min_size:.1f} KB")
        print(f"   Largest image  : {max_size:.1f} KB")
        print(f"   Average size   : {avg_size:.1f} KB")
        print(f"   Total dataset  : {total_size:.1f} MB")
    
    # --- Corrupted Images ---
    if corrupted_images:
        print(f"\n{'~' * 70}")
        print("[ALERT] CORRUPTED IMAGES")
        print(f"{'~' * 70}")
        for img_path, error in corrupted_images:
            print(f"   [BAD] {img_path}")
            print(f"         Error: {error}")
    else:
        print(f"\n   [OK] No corrupted images found! All {len(all_images)} images are valid.")
    
    # --- Non-Image Files ---
    if non_image_files:
        print(f"\n{'~' * 70}")
        print("[INFO] NON-IMAGE FILES (ignored)")
        print(f"{'~' * 70}")
        for f in non_image_files:
            print(f"   [SKIP] {f}")
    
    # --- Sample Images (show first 3 from first 2 folders) ---
    print(f"\n{'~' * 70}")
    print("[SAMPLE] SAMPLE IMAGE PATHS (first 2 folders)")
    print(f"{'~' * 70}")
    sample_folders = sorted(folder_images.keys())[:2]
    for folder_name in sample_folders:
        print(f"\n   [FOLDER] {folder_name}/")
        for img_path in folder_images[folder_name][:3]:
            print(f"      -> {img_path.name}")
    
    # --- Final Summary ---
    print(f"\n{'=' * 70}")
    print("   FINAL SUMMARY")
    print(f"{'=' * 70}")
    print(f"   [OK] {len(folder_images)} persons (folders)")
    print(f"   [OK] {len(all_images)} total images")
    print(f"   [OK] {len(corrupted_images)} corrupted images")
    print(f"   Ready for feature extraction: ", end="")
    
    if len(corrupted_images) == 0 and len(all_images) > 0:
        print("YES")
    elif len(corrupted_images) > 0:
        print(f"NO -- fix {len(corrupted_images)} corrupted images first")
    else:
        print("NO -- no images found")
    
    print(f"{'=' * 70}\n")
    
    # Return the collected data for potential use by other scripts
    return {
        "folder_images": dict(folder_images),
        "all_images": all_images,
        "corrupted_images": corrupted_images,
        "image_dimensions": image_dimensions,
        "total_persons": len(folder_images),
        "total_images": len(all_images),
    }


# =====================================================================
# RUN THE SCRIPT
# =====================================================================
# This block runs ONLY when you execute this file directly.
# It won't run if you import this file from another script.
# =====================================================================

if __name__ == "__main__":
    result = scan_dataset(DATASET_PATH)
