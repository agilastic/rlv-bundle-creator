python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller

pyinstaller `
  --windowed `
  --name "RLV Bundle Creator" `
  --paths src `
  src/rlv_bundle_creator/app.py
