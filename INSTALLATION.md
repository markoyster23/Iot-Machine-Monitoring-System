# Installation Guide (Windows 11)

## Prerequisites

- Python 3.10 or newer (tested on Python 3.14.7)
- PowerShell (Windows 11)

## Setup Steps

1. Open PowerShell and navigate to the project folder:
   ```powershell
   cd D:\ANTIGRAVITY\NILPETER
   ```

2. Create and activate a virtual environment (if not already present):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```

4. Launch the dashboard:
   ```powershell
   streamlit run app.py
   ```

5. Open the URL printed in the terminal (typically `http://localhost:8501`).
