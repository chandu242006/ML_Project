@echo off
rem Runs every stage on the AlexNet feature CSVs, one after another (keeps running after the terminal window is closed):
rem   1) meta model, normal     -> 3_meta_model\normal\results\run.log
rem   2) meta model, patched    -> 3_meta_model\patched\results\run.log
rem   3) 17 classifiers, normal -> 1_normal\results\ml_classifiers_run.log
rem   4) 17 classifiers, patched-> 2_patched\results\logs\run.log
cd /d "%~dp0"
set PYTHONWARNINGS=ignore
set N_JOBS=2
set PY=venv\Scripts\python.exe
for %%D in (normal patched) do (
    %PY% -u 3_meta_model\code\ml_meta_model_pipeline.py --data %%D > "3_meta_model\%%D\results\run.log" 2>&1
    echo EXIT %%D >> "3_meta_model\%%D\results\run.log"
)
%PY% -u 1_normal\code\ml_classifiers_pipeline.py > "1_normal\results\ml_classifiers_run.log" 2>&1
echo EXIT normal-classifiers >> "1_normal\results\ml_classifiers_run.log"
%PY% -u 2_patched\code\ml_classifiers_patch_pipeline.py > "2_patched\results\logs\run.log" 2>&1
echo EXIT patched-classifiers >> "2_patched\results\logs\run.log"
