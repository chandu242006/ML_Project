@echo off
rem VGG16 on the 2_patched data (features: 2_patched\features\vgg16_patch_features.csv)
rem   1) meta model (base + meta scheme) -> 3_meta_model\patched_vgg16\results\run.log
rem   2) 17 classifiers                  -> 2_patched\results\logs\run_vgg16.log
rem Re-extract features first only if needed: venv\Scripts\python.exe 2_patched\code\extract_vgg16_patches.py
cd /d "%~dp0"
set PYTHONWARNINGS=ignore
set N_JOBS=2
set PY=venv\Scripts\python.exe
if not exist "3_meta_model\patched_vgg16\results" mkdir "3_meta_model\patched_vgg16\results"
%PY% -u 3_meta_model\code\ml_meta_model_pipeline.py --data patched --cnn vgg16 > "3_meta_model\patched_vgg16\results\run.log" 2>&1
echo EXIT meta-vgg16 >> "3_meta_model\patched_vgg16\results\run.log"
set CNN=vgg16
%PY% -u 2_patched\code\ml_classifiers_patch_pipeline.py > "2_patched\results\logs\run_vgg16.log" 2>&1
echo EXIT classifiers-vgg16 >> "2_patched\results\logs\run_vgg16.log"
