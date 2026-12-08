"""
=============================================================================
EXTRACT_ALEXNET.PY — AlexNet Feature Extraction
=============================================================================
Project : Biometric Verification Through Handwritten Documents
Purpose : Extract 4096-dimensional feature vectors from every handwritten
          image using pretrained AlexNet.
Author  : Student
Date    : 2026-08-21
=============================================================================
WHAT THIS SCRIPT DOES:
1. Loads pretrained AlexNet (trained on ImageNet).
2. Removes the final classification layer (1000 ImageNet classes).
3. Processes every image through the modified AlexNet.
4. Extracts a 4096-dimensional feature vector for each image.
5. Saves all features as CSV and NumPy files.
WHICH LAYER IS USED?
    AlexNet's classifier section looks like this:
    
        classifier[0] = Dropout
        classifier[1] = Linear(9216 → 4096)   ← First FC layer
        classifier[2] = ReLU
        classifier[3] = Dropout
        classifier[4] = Linear(4096 → 4096)   ← Second FC layer
        classifier[5] = ReLU
        classifier[6] = Linear(4096 → 1000)   ← ImageNet classification (REMOVED)
    
    We REMOVE classifier[6] (the 1000-class ImageNet layer) and replace it
    with an Identity layer (which does nothing — just passes data through).
    
    So the output comes from classifier[5] (ReLU after the second FC layer),
    giving us a 4096-dimensional feature vector.
WHY THIS LAYER?
    - classifier[6] outputs 1000 ImageNet probabilities — useless for handwriting
    - classifier[5] outputs 4096 general-purpose features — these capture
      edges, textures, curves, and spatial patterns that are useful for ANY
      image task, including handwriting verification
OUTPUT:
    features/alexnet_features.csv  — Human-readable, can open in Excel
    features/alexnet_features.npy  — NumPy binary format, fast to load in Python
    features/alexnet_labels.npy    — Labels saved separately for the NPY format
USAGE:
    python scripts/extract_alexnet.py
=============================================================================
"""
# =====================================================================
# IMPORTS
# =====================================================================
import os
import sys
import time
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torchvision import models
from PIL import Image
from pathlib import Path
# Import our preprocessing functions from preprocess.py
# Since both files are in the scripts/ folder, we add that folder to Python's path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from preprocess import get_preprocessing_pipeline, load_and_preprocess_image
# =====================================================================
# CONFIGURATION — Set your paths here
# =====================================================================
# Path to the dataset (the "done" folder containing person subfolders)
DATASET_PATH = r"C:\Users\CHANDRA SEKHAR\OneDrive\Documents\MY_SUBJECTS\ML\data\done"
# Path to save the extracted features
FEATURES_DIR = r"C:\Users\CHANDRA SEKHAR\OneDrive\Documents\MY_SUBJECTS\ML\handwriting_biometric\features"
# Valid image extensions
VALID_EXTENSIONS = {".jpg", ".jpeg", ".png"}
# =====================================================================
# STEP 1: COLLECT ALL IMAGE PATHS AND LABELS
# =====================================================================
def collect_image_paths(dataset_path):
    """
    Recursively walk through the dataset and collect all image paths
    along with their person labels (parent folder name).
    
    Args:
        dataset_path (str): Path to the dataset root (the "done" folder).
    
    Returns:
        list of tuples: [(image_path, label), (image_path, label), ...]
        
    Example:
        [
            ("C:/.../done/A/page_1.jpg", "A"),
            ("C:/.../done/A/page_2.jpg", "A"),
            ("C:/.../done/AA/page_1.jpg", "AA"),
            ...
        ]
    """
    
    dataset_dir = Path(dataset_path)
    image_data = []
    
    # os.walk recursively visits every folder
    for dirpath, dirnames, filenames in os.walk(dataset_dir):
        for filename in filenames:
            # Build full path
            file_path = Path(dirpath) / filename
            
            # Check if this is a valid image file
            if file_path.suffix.lower() in VALID_EXTENSIONS:
                # The label is the parent folder name
                # e.g., "A" from ".../done/A/page_1.jpg"
                label = file_path.parent.name
                image_data.append((str(file_path), label))
    
    # Sort by label and then by filename for consistent ordering
    image_data.sort(key=lambda x: (x[1], x[0]))
    
    return image_data
# =====================================================================
# STEP 2: LOAD AND MODIFY ALEXNET FOR FEATURE EXTRACTION
# =====================================================================
def load_alexnet_feature_extractor(device):
    """
    Load pretrained AlexNet and modify it for feature extraction.
    
    Instead of outputting 1000 ImageNet class probabilities,
    the modified model outputs a 4096-dimensional feature vector.
    
    Args:
        device (torch.device): CPU or CUDA device.
    
    Returns:
        torch.nn.Module: Modified AlexNet model ready for feature extraction.
    """
    
    print("[MODEL] Loading pretrained AlexNet...")
    
    # Load AlexNet with pretrained ImageNet weights
    # weights="IMAGENET1K_V1" tells PyTorch to download and use
    # the weights trained on ImageNet (1.2 million images, 1000 classes)
    model = models.alexnet(weights="IMAGENET1K_V1")
    
    # ------------------------------------------------------------------
    # MODIFY THE MODEL: Remove the classification layer
    # ------------------------------------------------------------------
    # 
    # AlexNet's classifier (fully connected layers) looks like this:
    #
    #   classifier = Sequential(
    #       [0] Dropout(p=0.5)
    #       [1] Linear(9216, 4096)    ← FC layer 1
    #       [2] ReLU
    #       [3] Dropout(p=0.5)
    #       [4] Linear(4096, 4096)    ← FC layer 2
    #       [5] ReLU
    #       [6] Linear(4096, 1000)    ← ImageNet classifier (REMOVE THIS)
    #   )
    #
    # We replace [6] with nn.Identity(), which is a "do nothing" layer.
    # This means the model's output will be the 4096 values from [5] (ReLU).
    # ------------------------------------------------------------------
    
    model.classifier[6] = nn.Identity()
    
    print("[MODEL] Removed final classification layer (1000 → Identity)")
    print("[MODEL] Output will be 4096-dimensional feature vectors")
    
    # Move the model to the device (CPU or GPU)
    model = model.to(device)
    
    # Set the model to EVALUATION mode
    # This is CRITICAL because:
    #   - Dropout layers are DISABLED (they're only for training)
    #   - BatchNorm layers use stored statistics (if any)
    # If you forget this, Dropout will randomly zero out features,
    # giving different results each time you run the script!
    model.eval()
    
    print("[MODEL] Model set to evaluation mode")
    print(f"[MODEL] Model loaded on: {device}")
    
    return model
# =====================================================================
# STEP 3: EXTRACT FEATURES FROM ALL IMAGES
# =====================================================================
def extract_features(model, image_data, pipeline, device):
    """
    Pass every image through AlexNet and collect the feature vectors.
    
    Args:
        model: The modified AlexNet model.
        image_data: List of (image_path, label) tuples.
        pipeline: The preprocessing pipeline from preprocess.py.
        device: CPU or CUDA device.
    
    Returns:
        features_array: NumPy array of shape (num_images, 4096)
        labels_list: List of label strings
        paths_list: List of image path strings
    """
    
    total_images = len(image_data)
    print(f"\n[EXTRACT] Processing {total_images} images...")
    print("-" * 60)
    
    # Lists to store results
    all_features = []   # Will hold 4096-dim vectors
    all_labels = []     # Will hold person labels ("A", "AA", etc.)
    all_paths = []      # Will hold image file paths
    
    # Track failed images
    failed_images = []
    
    # Record start time to estimate remaining time
    start_time = time.time()
    
    # ------------------------------------------------------------------
    # Process each image one at a time
    # ------------------------------------------------------------------
    # We use torch.no_grad() to disable gradient computation.
    # Gradients are only needed for TRAINING a model.
    # Since we're only extracting features (forward pass), disabling
    # gradients saves memory and speeds things up.
    # ------------------------------------------------------------------
    
    with torch.no_grad():
        
        for idx, (image_path, label) in enumerate(image_data):
            
            # Print progress every image (with percentage and ETA)
            if (idx + 1) % 10 == 0 or idx == 0 or (idx + 1) == total_images:
                elapsed = time.time() - start_time
                if idx > 0:
                    per_image = elapsed / idx
                    remaining = per_image * (total_images - idx)
                    eta_str = f"ETA: {remaining:.0f}s"
                else:
                    eta_str = "ETA: calculating..."
                
                print(f"   [{idx + 1:>4d}/{total_images}] "
                      f"({(idx + 1) / total_images * 100:5.1f}%) "
                      f"Processing: {Path(image_path).name:<15s} "
                      f"Label: {label:<5s} {eta_str}")
            
            # --- Preprocess the image ---
            # This applies: RGB conversion → Resize(256) → CenterCrop(224)
            #               → ToTensor → Normalize(ImageNet mean/std)
            input_tensor = load_and_preprocess_image(image_path, pipeline)
            
            if input_tensor is None:
                # Image couldn't be loaded (corrupted, missing, etc.)
                failed_images.append(image_path)
                continue
            
            # Move the tensor to the same device as the model (CPU or GPU)
            input_tensor = input_tensor.to(device)
            
            # --- Pass through AlexNet ---
            # The model returns a tensor of shape (1, 4096)
            # because we replaced the last layer with Identity()
            feature_vector = model(input_tensor)
            
            # Move back to CPU and convert to NumPy array
            # .cpu()     → move from GPU to CPU (no-op if already on CPU)
            # .squeeze() → remove the batch dimension: (1, 4096) → (4096,)
            # .numpy()   → convert PyTorch tensor to NumPy array
            feature_vector = feature_vector.cpu().squeeze().numpy()
            
            # Store the results
            all_features.append(feature_vector)
            all_labels.append(label)
            all_paths.append(image_path)
    
    # --- Summary ---
    elapsed_total = time.time() - start_time
    print("-" * 60)
    print(f"[DONE] Feature extraction complete!")
    print(f"   Successfully processed : {len(all_features)} images")
    print(f"   Failed images          : {len(failed_images)}")
    print(f"   Feature vector size    : {all_features[0].shape[0]} dimensions")
    print(f"   Total time             : {elapsed_total:.1f} seconds")
    print(f"   Average per image      : {elapsed_total / len(all_features):.3f} seconds")
    
    if failed_images:
        print(f"\n[WARNING] These images could not be processed:")
        for fp in failed_images:
            print(f"   [FAILED] {fp}")
    
    # Convert list of arrays to a single 2D NumPy array
    # Shape: (num_images, 4096)
    features_array = np.array(all_features)
    
    return features_array, all_labels, all_paths
# =====================================================================
# STEP 4: SAVE FEATURES TO CSV AND NUMPY FILES
# =====================================================================
def save_features(features_array, labels_list, paths_list, features_dir):
    """
    Save the extracted features in two formats:
    
    1. CSV  — Human-readable, can open in Excel
                Columns: Image_Name | Label | Feature_1 | ... | Feature_4096
    
    2. NPY  — NumPy binary format, much faster to load in Python
                Saves features and labels as separate .npy files
    
    Args:
        features_array: NumPy array of shape (num_images, 4096)
        labels_list: List of label strings
        paths_list: List of image path strings
        features_dir: Directory to save the files
    """
    
    # Create the features directory if it doesn't exist
    os.makedirs(features_dir, exist_ok=True)
    
    num_images, num_features = features_array.shape
    
    # ------------------------------------------------------------------
    # FORMAT 1: Save as CSV
    # ------------------------------------------------------------------
    print(f"\n[SAVE] Saving as CSV...")
    
    # Create column names: Image_Name, Label, Feature_1, Feature_2, ..., Feature_4096
    feature_columns = [f"Feature_{i+1}" for i in range(num_features)]
    all_columns = ["Image_Name", "Label"] + feature_columns
    
    # Build a DataFrame
    # First, create a dictionary with Image_Name and Label
    data_dict = {
        "Image_Name": [Path(p).name for p in paths_list],  # Just filename, not full path
        "Label": labels_list,
    }
    
    # Add each feature as a column
    for i in range(num_features):
        data_dict[f"Feature_{i+1}"] = features_array[:, i]
    
    df = pd.DataFrame(data_dict)
    
    csv_path = os.path.join(features_dir, "alexnet_features.csv")
    df.to_csv(csv_path, index=False)
    
    print(f"   [OK] CSV saved: {csv_path}")
    print(f"        Shape: {df.shape[0]} rows × {df.shape[1]} columns")
    print(f"        (2 metadata columns + {num_features} feature columns)")
    
    # ------------------------------------------------------------------
    # FORMAT 2: Save as NumPy (.npy)
    # ------------------------------------------------------------------
    print(f"\n[SAVE] Saving as NumPy...")
    
    npy_features_path = os.path.join(features_dir, "alexnet_features.npy")
    npy_labels_path = os.path.join(features_dir, "alexnet_labels.npy")
    
    # Save the feature vectors (2D array: num_images × 4096)
    np.save(npy_features_path, features_array)
    
    # Save the labels (1D array of strings)
    np.save(npy_labels_path, np.array(labels_list))
    
    print(f"   [OK] Features saved: {npy_features_path}")
    print(f"        Shape: {features_array.shape}")
    print(f"   [OK] Labels saved: {npy_labels_path}")
    print(f"        Shape: ({len(labels_list)},)")
    
    # ------------------------------------------------------------------
    # EXPLAIN THE DIFFERENCE
    # ------------------------------------------------------------------
    csv_size = os.path.getsize(csv_path) / (1024 * 1024)  # MB
    npy_size = os.path.getsize(npy_features_path) / (1024 * 1024)  # MB
    
    print(f"\n[INFO] File size comparison:")
    print(f"   CSV file  : {csv_size:.2f} MB  (human-readable, slower to load)")
    print(f"   NPY file  : {npy_size:.2f} MB  (binary format, ~10x faster to load)")
    print(f"   Recommendation: Use NPY for ML training, CSV for inspection/Excel")
    
    return csv_path, npy_features_path
# =====================================================================
# MAIN — Run everything
# =====================================================================
if __name__ == "__main__":
    
    print("=" * 70)
    print("   ALEXNET FEATURE EXTRACTION")
    print("   Biometric Verification Through Handwritten Documents")
    print("=" * 70)
    
    # ------------------------------------------------------------------
    # A. Determine the device (CPU or GPU)
    # ------------------------------------------------------------------
    if torch.cuda.is_available():
        device = torch.device("cuda")
        gpu_name = torch.cuda.get_device_name(0)
        print(f"\n[DEVICE] Using GPU: {gpu_name}")
    else:
        device = torch.device("cpu")
        print(f"\n[DEVICE] Using CPU (no GPU detected)")
        print(f"         This will be slower but will still work fine.")
    
    # ------------------------------------------------------------------
    # B. Collect all image paths
    # ------------------------------------------------------------------
    print(f"\n[DATASET] Scanning: {DATASET_PATH}")
    image_data = collect_image_paths(DATASET_PATH)
    
    if len(image_data) == 0:
        print("[ERROR] No images found! Check the DATASET_PATH.")
        sys.exit(1)
    
    print(f"[DATASET] Found {len(image_data)} images")
    
    # Show a few examples
    unique_labels = sorted(set(label for _, label in image_data))
    print(f"[DATASET] Found {len(unique_labels)} persons: {', '.join(unique_labels[:10])}{'...' if len(unique_labels) > 10 else ''}")
    
    # ------------------------------------------------------------------
    # C. Load the preprocessing pipeline
    # ------------------------------------------------------------------
    pipeline = get_preprocessing_pipeline()
    print(f"\n[PREPROCESS] ImageNet preprocessing pipeline loaded")
    
    # ------------------------------------------------------------------
    # D. Load AlexNet (modified for feature extraction)
    # ------------------------------------------------------------------
    model = load_alexnet_feature_extractor(device)
    
    # ------------------------------------------------------------------
    # E. Extract features from all images
    # ------------------------------------------------------------------
    features_array, labels_list, paths_list = extract_features(
        model, image_data, pipeline, device
    )
    
    # ------------------------------------------------------------------
    # F. Save the features
    # ------------------------------------------------------------------
    save_features(features_array, labels_list, paths_list, FEATURES_DIR)
    
    # ------------------------------------------------------------------
    # G. Final summary
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}")
    print(f"   ALEXNET EXTRACTION — COMPLETE")
    print(f"{'=' * 70}")
    print(f"   Total images processed : {len(labels_list)}")
    print(f"   Feature vector size    : {features_array.shape[1]}")
    print(f"   Total feature matrix   : {features_array.shape}")
    print(f"   Unique persons         : {len(set(labels_list))}")
    print(f"   Files saved in         : {FEATURES_DIR}")
    print(f"{'=' * 70}\n")