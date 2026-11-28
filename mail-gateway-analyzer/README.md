# Mail Gateway Analyzer

Offline Windows desktop application for Trend Micro Deep Discovery Email Inspector 5.1 in MTA mode.

The interface reads local CSV, XLSX, JSON, and LEEF exports. It normalizes delivery state, correlates message tracking with detections and quarantine, and scores recipient exposure from those records. It does not call network services.

## Run

```bash
python -m pip install -r requirements.txt
python main.py
```

Requires Python 3.11+ and PySide6. The database is created under the user data directory (`%LOCALAPPDATA%\MailGatewayAnalyzer` on Windows).

## Offline Windows setup

`MailGatewayAnalyzer-1.0.0-Setup.exe` installs the application for the current Windows user. The target PC does not need Python or an internet connection. The setup file itself contains the interpreter and libraries.

Build that file from this directory on a machine that can download the Windows wheels once:

```bash
bash packaging/build_offline_setup.sh
```

The installer is written to `packaging/build/nsis/MailGatewayAnalyzer-1.0.0-Setup.exe`. Copy that single file to the analyst PC and run it. Shortcuts appear in the Start menu. Data stays in `%LOCALAPPDATA%\MailGatewayAnalyzer`.

## Windows package from source

On Windows, a folder build is also available:

```bat
pyinstaller mail_gateway_analyzer.spec
```

The windowed executable is `dist\MailGatewayAnalyzer\MailGatewayAnalyzer.exe`. Copy the whole `dist\MailGatewayAnalyzer` folder, not only the exe.

## Tests

```bash
python -m unittest tests.test_engine tests.test_ui
```
