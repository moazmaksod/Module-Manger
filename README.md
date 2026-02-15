# Silkroad Module Manager

A graphical user interface (GUI) application for managing Silkroad Online server modules.

This tool allows you to:
- Start and stop individual server modules.
- Inject DLLs into running modules.
- Show or hide module windows.
- Monitor CPU and RAM usage for each module.
- Perform bulk actions like starting, stopping, showing, or hiding all modules.

## Prerequisites

- Windows operating system
- Python 3

## Installation

1.  Clone this repository or download the source code.
2.  Install the required Python packages:
    ```bash
    pip install -r requirements.txt
    ```
3.  Configure the paths to your server module executables and any DLLs you wish to inject.

## Usage

1.  Run the application:
    ```bash
    python Manager.py
    ```
2.  For each module, click the "⚙" button to open the configuration window.
3.  In the configuration window, set the path to the module's executable (`.exe`) and, optionally, a DLL to inject.
4.  Click "Save Settings".
5.  Once configured, you can use the "Start", "Stop", "Hide", and "Show" buttons for each module.

## Configuration

The application uses a `config.json` file to store the paths for each module's executable and DLL. You can edit this file manually or use the in-app configuration editor.

Example `config.json`:
```json
{
    "GlobalManager": {
        "exe": "C:\path	o\GlobalManager.exe",
        "dll": "C:\path	o\some.dll",
        "hidden": false
    },
    ...
}
```

## Building

This project uses PyInstaller to create a standalone executable. To build the executable, run:
```bash
pyinstaller SR_Module_Manager.spec
```
The distributable will be in the `dist` folder.
