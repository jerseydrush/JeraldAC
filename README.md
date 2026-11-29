# 🖱️ JeraldAC (Jerald Auto Clicker)

[![Last update](https://img.shields.io/badge/version-1.0.2-0067C0.svg)](https://github.com/jerseydrush/JeraldAC)
[![License](https://img.shields.io/badge/license-MIT-white.svg)](LICENSE)

[🇺🇸 English](#-english-version) • [🇷🇺 Русский](#-русская-версия)

---

## 🇺🇸 English Version

A lightweight, fast, and customizable desktop auto clicker built with Python, `tkinter`, `pynput`, and `Pillow`. **JeraldAC** features a Windows 11-inspired dark interface with blue accents, full compatibility with both Windows 10 and Windows 11, global hotkey toggling, multiple mouse click modes, an **Always on Top** option, and automatic settings persistence.

---

### ✨ Key Features

- **Windows 11 Dark UI (Windows 10 & 11 Compatible):**
  * Clean dark palette (`#1C1C1C` / `#252526`) with Windows 11 blue accent controls (`#0067C0`), custom radio buttons, and checkboxes.
  * Automatically centers on the primary screen on launch and displays the custom `files/jerald.ico` icon in both the title bar and Windows taskbar via explicit `AppUserModelID`.
  * Displays the centered banner image (`files/jerald.png`) above the controls.
- **Always on Top Mode:**
  * Toggle whether the **JeraldAC** window stays above all other windows using the **Always on Top** checkbox.
- **Customizable Global Hotkey (`F6` by default):**
  * Toggle clicking on/off from anywhere in Windows using a global keyboard listener.
  * Rebind the toggle trigger to any keyboard key directly in the UI via the **Change Key** button.
- **Flexible Mouse Click Modes:**
  * **Left Click Only (LMB)** — standard left mouse button clicking.
  * **Right Click Only (RMB)** — standard right mouse button clicking.
  * **Both Simultaneously (LMB + RMB)** — presses and releases both mouse buttons together as closely as possible.
- **Precision Click Interval:**
  * Configure delay using both **seconds (`sec`)** and **milliseconds (`ms`)** with a safe minimum threshold (`5 ms`) to keep the UI and hotkey listener responsive.
- **Automatic Settings Persistence:**
  * Automatically saves your click interval, mouse button mode, custom hotkey, and **Always on Top** state to `settings.json` next to the script or executable and restores them on the next launch.

---

### 🛠️ Installation & Setup

#### 1. Requirements
- Windows 10 or Windows 11.
- Python 3.9 or higher (Python 3.11+ recommended).

#### 2. Clone & Install Dependencies
Clone the repository and install the required packages from `requirements.txt`:

```bash
git clone https://github.com/jerseydrush/JeraldAC.git
cd JeraldAC
py -3.11 -m pip install -r requirements.txt
```

#### 3. Run the Auto Clicker
Start the application:

```bash
py -3.11 jerald_ac.py
```

*Note: Keep `JeraldAC.exe` inside its own dedicated folder because `settings.json` is created next to the executable. To click inside applications or games running with elevated privileges, launch your terminal or the built executable as Administrator.*

#### 4. Optional: Build Standalone `.exe` with PyInstaller
Package **JeraldAC** into a single executable with bundled assets:

```bash
py -3.11 -m pip install pyinstaller
py -3.11 -m PyInstaller --noconsole --onefile --name JeraldAC --version-file version_info.txt --icon=files/jerald.ico --add-data "files/jerald.ico;files" --add-data "files/jerald.png;files" jerald_ac.py
```

---

### 📁 Project Structure

- `jerald_ac.py` — main application code, Windows 11 dark UI, **Always on Top** toggle, global hotkey listener, and background click loop.
- `requirements.txt` — list of dependencies (`pynput`, `pillow`).
- `files/jerald.png` — banner image displayed centered above the UI controls.
- `files/jerald.ico` — application icon used for the window title bar, Windows taskbar, and `.exe` build.
- `settings.json` — saved user preferences for interval, click mode, hotkey, and **Always on Top**, created next to the script or `.exe` *(created automatically)*.
- `LICENSE` — MIT License file.

---

## 🇷🇺 Русская версия

Лёгкий, быстрый и настраиваемый авто-кликер для Windows, написанный на Python с использованием `tkinter`, `pynput` и `Pillow`. **JeraldAC** выполнен в тёмной теме с синими акцентами в стиле Windows 11, стабильно работает как на Windows 10, так и на Windows 11, поддерживает глобальную горячую клавишу включения/выключения, разные режимы клика, режим **поверх всех окон** и автоматическое сохранение настроек.

---

### ✨ Основные возможности

- **Тёмный интерфейс в стиле Windows 11 (поддержка Windows 10 и 11):**
  * Тёмная цветовая палитра (`#1C1C1C` / `#252526`) с синими акцентными кнопками (`#0067C0`), кастомными радио-кнопками и чекбоксами.
  * Автоматическое центрирование окна по экрану при запуске и отображение иконки `files/jerald.ico` как в заголовке окна, так и на панели задач Windows (через `AppUserModelID`).
  * Отображение логотипа/изображения `files/jerald.png` по центру над элементами управления.
- **Режим поверх всех окон (Always on Top):**
  * Галочка **Always on Top** позволяет удерживать окно кликера поверх остальных окон.
- **Настраиваемая глобальная горячая клавиша (`F6` по умолчанию):**
  * Мгновенное переключение кликера вкл/выкл из любого окна в системе.
  * Возможность переназначить клавишу запуска на любую другую клавишу клавиатуры прямо в интерфейсе через кнопку **Change Key**.
- **Три режима клика мышью:**
  * **Left Click Only (LMB)** — клики только левой кнопкой мыши.
  * **Right Click Only (RMB)** — клики только правой кнопкой мыши.
  * **Both Simultaneously (LMB + RMB)** — одновременное нажатие и отпускание обеих кнопок мыши (ЛКМ + ПКМ).
- **Гибкая настройка периодичности:**
  * Задание интервала кликов в **секундах (`sec`)** и **миллисекундах (`ms`)** с защитным минимальным порогом (`5 мс`), чтобы интерфейс и перехват клавиш всегда оставались отзывчивыми.
- **Автоматическое сохранение настроек:**
  * Интервал клика, выбранный режим кнопок мыши, назначенная горячая клавиша и состояние **Always on Top** автоматически сохраняются в `settings.json` рядом со скриптом или `.exe` и восстанавливаются при следующем запуске.

---

### 🛠️ Установка и запуск

#### 1. Требования
- Windows 10 или Windows 11.
- Python 3.9 или выше (рекомендуется Python 3.11+).

#### 2. Клонирование и установка зависимостей
Склонируйте репозиторий и установите необходимые библиотеки из `requirements.txt`:

```bash
git clone https://github.com/jerseydrush/JeraldAC.git
cd JeraldAC
py -3.11 -m pip install -r requirements.txt
```

#### 3. Запуск авто-кликера
Запустите основной скрипт:

```bash
py -3.11 jerald_ac.py
```

*Примечание: держите `JeraldAC.exe` в отдельной папке, так как файл `settings.json` создаётся рядом с исполняемым файлом. Если нужно, чтобы кликер срабатывал внутри окон или игр, запущенных от имени администратора, запускайте терминал или собранный `.exe` файл от имени администратора.*

#### 4. Опционально: сборка в один `.exe` через PyInstaller
Соберите **JeraldAC** в автономный исполняемый файл вместе с иконкой и изображением:

```bash
py -3.11 -m pip install pyinstaller
py -3.11 -m PyInstaller --noconsole --onefile --name JeraldAC --version-file version_info.txt --icon=files/jerald.ico --add-data "files/jerald.ico;files" --add-data "files/jerald.png;files" jerald_ac.py
```

---

### 📁 Структура файлов проекта

- `jerald_ac.py` — основной код программы, интерфейс в стиле Windows 11, переключатель **Always on Top**, глобальный перехват клавиш и фоновый цикл кликов.
- `requirements.txt` — список зависимостей (`pynput`, `pillow`).
- `files/jerald.png` — изображение, отображаемое по центру над интерфейсом.
- `files/jerald.ico` — иконка приложения для окна, панели задач Windows и сборки `.exe`.
- `settings.json` — сохранённые настройки интервала, режима кликов, горячей клавиши и **Always on Top**, создаётся рядом со скриптом или `.exe` *(создаётся автоматически)*.
- `LICENSE` — файл лицензии MIT.