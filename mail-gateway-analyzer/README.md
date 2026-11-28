# Mail Gateway Analyzer

Offline Windows desktop application for Trend Micro Deep Discovery Email Inspector 5.1 in MTA mode.

The interface reads local CSV, XLSX, JSON, and LEEF exports. It normalizes delivery state, correlates message tracking with detections and quarantine, and scores recipient exposure from those records. It does not call network services.

## Run

```bash
python -m pip install -r requirements.txt
python main.py
```

Requires Python 3.11+ and PySide6. The database is created under the user data directory (`%LOCALAPPDATA%\MailGatewayAnalyzer` on Windows).

## Windows package

From this directory on Windows:

```bat
pyinstaller mail_gateway_analyzer.spec
```

The windowed executable is `dist\MailGatewayAnalyzer\MailGatewayAnalyzer.exe`.

## Tests

```bash
python -m unittest tests.test_engine tests.test_ui
```
