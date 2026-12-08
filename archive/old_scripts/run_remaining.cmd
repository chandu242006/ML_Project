@echo off
setlocal enabledelayedexpansion
rem Runs the remaining classifiers one per process (low memory: one worker),
rem merging each into ml_classifiers_patch_results.xlsx. Keeps running after the terminal window is closed.
cd /d "%~dp0.."
set N_JOBS=1
set PYTHONWARNINGS=ignore
set LOG=ml_classifiers_patch_based\run_part3.log
echo START %date% %time% > %LOG%
for %%C in ("Voting" "Stacking" "SVM" "Naive Bayes" "Neural Network (MLP)") do (
    venv\Scripts\python.exe -u ml_classifiers_patch_based\ml_classifiers_patch_pipeline.py %%C >> %LOG% 2>&1
    echo EXIT %%C !errorlevel! >> %LOG%
)
echo ALL DONE %date% %time% >> %LOG%
