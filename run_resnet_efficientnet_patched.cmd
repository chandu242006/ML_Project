@echo off
rem ResNet50 and EfficientNet-B0 on the 2_patched data, one after the other:
rem   meta model    -> 3_meta_model\patched_<cnn>\results\run.log
rem   17 classifiers -> 2_patched\results\logs\run_<cnn>.log  (results: ml_classifiers_patch_results_<cnn>.xlsx)
rem Features first (only if missing): venv\Scripts\python.exe 2_patched\code\extract_cnn_patches.py <cnn>
cd /d "%~dp0"
set PYTHONWARNINGS=ignore
set N_JOBS=2
set PY=venv\Scripts\python.exe
for %%C in (resnet50 efficientnet) do (
    if not exist "3_meta_model\patched_%%C\results" mkdir "3_meta_model\patched_%%C\results"
    %PY% -u 3_meta_model\code\ml_meta_model_pipeline.py --data patched --cnn %%C > "3_meta_model\patched_%%C\results\run.log" 2>&1
    echo EXIT meta-%%C >> "3_meta_model\patched_%%C\results\run.log"
    set CNN=%%C
    %PY% -u 2_patched\code\ml_classifiers_patch_pipeline.py > "2_patched\results\logs\run_%%C.log" 2>&1
    echo EXIT classifiers-%%C >> "2_patched\results\logs\run_%%C.log"
)
