# GUI Agent

Windows-first local GUI agent built with **LangGraph**, **asyncio**, **Ollama**, and a **hybrid structural + vision perception pipeline**.

The agent executes a user goal by observing the desktop, planning the next step, and performing actions such as clicking, typing, pressing keys, or waiting.

## Features

* async LangGraph agent loop: **observe → plan → act**
* local Ollama integration for vision / text planning
* hybrid perception:

  * screenshot capture
  * OCR
  * Windows UI tree extraction
  * structural merge
  * optional Set-of-Mark overlay
* builtin Windows planner for simple app-launch flows
* action execution with mouse / keyboard control
* active window detection
* stagnation detection and trace logging
* AMD-safe screenshot resizing before vision inference
* dry-run mode

## Project structure

```text
app/
  actions/
  core/
  llm/
  perception/
  utils/
  main.py
```

## Run

Dry run:

```bash
python -m app.main --goal "Open Notepad and type hello world" --dry-run
```

Real execution:

```bash
python -m app.main --goal "Open Notepad and type hello world"
```

## Modes

* `auto` — hybrid mode, prefers structural planning and falls back to vision when needed
* `structural` — force OCR + UI tree path
* `vision` — force screenshot + vision planning

## Current stack

* **LangGraph**
* **Ollama**
* **pyautogui**
* **pytesseract**
* **pywinauto**
* **Pillow**

## Safety

`pyautogui.FAILSAFE = True`

Move the mouse to the **top-left corner** to interrupt execution.

## Notes

This is a practical starter for a local desktop agent, not a finished production system.
It is designed to be extended with:

* stronger planners
* better UI element grounding
* improved SoM generation
* more reliable app-specific automation flows
