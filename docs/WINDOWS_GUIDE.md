# Windows PowerShell Guide & Troubleshooting

## Running Commands in PowerShell
PowerShell uses `$env:PYTHONPATH = "src"` (NOT Linux `PYTHONPATH=src ...`):
```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
python -m ai_orchestrator dashboard
```

## Avoiding Indentation Corruption From DeepSeek / Gemini Web
1. Do NOT drag-select rendered text from the AI chat window.
2. Click the website's **Copy code** icon on the code block (or download the `.py` file if offered).
3. In the dashboard, either drag-and-drop the file or switch **Import Mode** to **Raw Source** and paste.
4. Click **Preview Extraction** before importing to catch BOM, smart quotes, or flattened indentation early.
