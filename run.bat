@echo off
cd /d "%~dp0"
python -m streamlit run app.py 2>nul || py -3 -m streamlit run app.py 2>nul || (
  echo Python이 없거나 streamlit이 설치되지 않았습니다.
  echo   pip install -r requirements.txt
  echo   python -m streamlit run app.py
  pause
)
