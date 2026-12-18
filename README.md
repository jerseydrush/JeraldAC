# 🖱️ JeraldAC (Jerald Auto Clicker)

[![Version](https://img.shields.io/badge/version-1.0.4-0067C0.svg)](https://github.com/jerseydrush/JeraldAC)
[![License](https://img.shields.io/badge/license-MIT-white.svg)](LICENSE)

[English](#english) • [Українська](#українська) • [Русский](#русский)

---

## English

A lightweight, fast, and customizable desktop auto clicker built with Python, `tkinter`, `pynput`, and `Pillow`. **JeraldAC** features a Windows 11-inspired dark interface with blue accents, full compatibility with both Windows 10 and Windows 11, global hotkey toggling, mouse and multi-key input modes, configurable press duration, an **Always on Top** option, and automatic settings persistence.

---

### ✨ Key Features

- **Windows 11 Dark UI (Windows 10 & 11 Compatible):**
  * Clean dark palette (`#1C1C1C` / `#252526`) with Windows 11 blue accent controls (`#0067C0`), custom radio buttons, and checkboxes.
  * Automatically centers on the primary screen on launch and displays the custom `files/jerald.ico` icon in both the title bar and Windows taskbar via explicit `AppUserModelID`.
  * Displays the centered banner image (`files/jerald.png`) above the controls.
  * Keeps the start/stop button visible at the bottom and provides smooth mouse-wheel scrolling for settings that exceed the window height.
- **Always on Top Mode:**
  * Toggle whether the **JeraldAC** window stays above all other windows using the **Always on Top** checkbox.
- **Customizable Global Hotkey (`F6` by default):**
  * Toggle clicking on/off from anywhere in Windows using a global keyboard listener.
  * Rebind the toggle trigger to any keyboard key directly in the UI via the **Change Key** button.
- **Flexible Mouse Click Modes:**
  * **Left Click Only (LMB)** — standard left mouse button clicking.
  * **Right Click Only (RMB)** — standard right mouse button clicking.
  * **Both Simultaneously (LMB + RMB)** — presses and releases both mouse buttons together as closely as possible.
  * Choose a fixed screen position with **Pick point**. Esc cancels and **Reset** restores clicking at the cursor. From December through February, ❄ toggles snowfall and a white footer shadow.
- **Keyboard and Combined Input Modes:**
  * Choose **Mouse Only**, **Keyboard Only**, or **Mouse + Keyboard** as the input mode.
  * Use **Choose Keys** to capture one or more keys: hold them together, then release them to save the selection.
  * In **Mouse + Keyboard** mode, select **Left Click Only**, **Right Click Only**, or **Both Simultaneously** separately to choose which mouse buttons are pressed with the selected keys.
- **Precision Click Interval:**
  * Configure delay using both **seconds (`sec`)** and **milliseconds (`ms`)** with a safe minimum threshold (`5 ms`) to keep the UI and hotkey listener responsive.
- **Configurable Press Duration:**
  * Set how long the selected mouse button(s) or keyboard key stay pressed using **seconds (`sec`)** and **milliseconds (`ms`)**. The configured click interval remains a pause after each press is released.
- **Automatic Settings Persistence:**
  * Automatically saves your click interval, press duration, input mode, selected mouse buttons and keyboard keys, custom hotkey, and **Always on Top** state to `settings.json` next to the script or executable and restores them on the next launch.
- **`settings.json` Field Reference:**
  * `sec` and `ms` make up the pause after each press is released. For example, `sec: "0"` and `ms: "100"` means a 100 ms pause; the minimum interval is 5 ms.
  * `duration_sec` and `duration_ms` make up how long the selected inputs are held down. For example, `"0"` seconds and `"50"` milliseconds holds them for 50 ms.
  * `input_mode` is `mouse`, `keyboard`, or `combined`; `mode` is `left`, `right`, or `both` and selects the mouse buttons for the mouse and combined modes.
  * `keyboard_keys` is the list of selected key tokens (for example, `["Char.c", "Char.d"]`). `keyboard_key` is retained for compatibility with older single-key settings; when `keyboard_keys` exists, that list is used.
  * `hotkey` stores the global start/stop key or combination (for example, `Key.f6`); `always_on_top` is a Boolean (`true` or `false`).
  * Settings are saved automatically as you change them in the app. Normally, use the UI rather than editing this file manually.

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
- `settings.json` — saved user preferences for interval, press duration, input mode, mouse buttons, keyboard keys, hotkey, and **Always on Top**, created next to the script or `.exe` *(created automatically)*.
- `LICENSE` — MIT License file.

---

## Українська

Легкий, швидкий і налаштовуваний автоклікер для Windows, створений на Python із використанням `tkinter`, `pynput` і `Pillow`. **JeraldAC** має темний інтерфейс із синіми акцентами у стилі Windows 11, підтримує Windows 10 і 11, глобальну клавішу перемикання, режими введення мишею та кількома клавішами, налаштування тривалості натискання, режим **Always on Top** і автоматичне збереження параметрів.

---

### ✨ Основні можливості

- **Темний інтерфейс у стилі Windows 11 (сумісний із Windows 10 і 11):**
  * Темна палітра (`#1C1C1C` / `#252526`) із синіми акцентами (`#0067C0`), власними радіокнопками та прапорцями.
  * Автоматичне центрування вікна на головному екрані та відображення іконки `files/jerald.ico` у заголовку й на панелі завдань Windows.
  * Банер `files/jerald.png` відображається над елементами керування.
  * Кнопка запуску/зупинки залишається внизу вікна; параметри можна плавно прокручувати коліщатком миші.
- **Режим Always on Top:**
  * Прапорець **Always on Top** утримує вікно JeraldAC поверх інших вікон.
- **Глобальна гаряча клавіша (за замовчуванням `F6`):**
  * Перемикайте автоклікер з будь-якого вікна Windows.
  * Перепризначте клавішу або комбінацію за допомогою кнопки **Change Key**.
- **Режими кліку мишею:**
  * **Left Click Only (LMB)** — натискання лише лівої кнопки миші.
  * **Right Click Only (RMB)** — натискання лише правої кнопки миші.
  * **Both Simultaneously (LMB + RMB)** — одночасне натискання й відпускання обох кнопок.
  * Виберіть точку на екрані через **Pick point**. Esc скасовує вибір, **Reset** повертає кліки за курсором. З грудня до кінця лютого ❄ перемикає сніг і білу тінь внизу.
- **Режими клавіатури та комбінованого введення:**
  * Виберіть **Mouse Only**, **Keyboard Only** або **Mouse + Keyboard**.
  * Щоб задати клавіші, натисніть **Choose Keys**, затисніть потрібні клавіші разом і відпустіть їх.
  * У режимі **Mouse + Keyboard** окремо виберіть, які кнопки миші натискати разом із клавішами.
- **Налаштування інтервалу:**
  * Задайте паузу в секундах (`sec`) і мілісекундах (`ms`). Мінімальний інтервал — 5 мс.
- **Налаштування тривалості натискання:**
  * Задайте, скільки утримувати кнопку миші або клавіші. Інтервал починається після відпускання натискання.
- **Автоматичне збереження параметрів:**
  * Інтервал, тривалість, режими введення, кнопки миші, клавіші, гаряча клавіша й стан **Always on Top** зберігаються у `settings.json` поруч зі скриптом або `.exe` та відновлюються під час наступного запуску.
- **Поля `settings.json`:**
  * `sec` і `ms` задають паузу після відпускання; наприклад, `"0"` секунд і `"100"` мілісекунд означають паузу 100 мс.
  * `duration_sec` і `duration_ms` задають тривалість утримання; `"0"` секунд і `"50"` мілісекунд означають утримання 50 мс.
  * `input_mode`: `mouse`, `keyboard` або `combined`; `mode`: `left`, `right` або `both` — вибір кнопок миші для режимів із мишею.
  * `keyboard_keys` містить список вибраних клавіш, наприклад `["Char.c", "Char.d"]`. `keyboard_key` збережено для сумісності зі старими налаштуваннями однієї клавіші.
  * `hotkey` зберігає глобальну клавішу або комбінацію, наприклад `Key.f6`; `always_on_top` має значення `true` або `false`.

---

### 🛠️ Встановлення та запуск

#### 1. Вимоги
- Windows 10 або Windows 11.
- Python 3.9 або новіший (рекомендовано Python 3.11+).

#### 2. Клонування та встановлення залежностей
Клонуйте репозиторій і встановіть потрібні пакети з `requirements.txt`:

```bash
git clone https://github.com/jerseydrush/JeraldAC.git
cd JeraldAC
py -3.11 -m pip install -r requirements.txt
```

#### 3. Запуск автоклікера

```bash
py -3.11 jerald_ac.py
```

*Примітка: зберігайте `JeraldAC.exe` в окремій папці, оскільки `settings.json` створюється поруч із виконуваним файлом. Щоб працювати з програмами чи іграми, запущеними з правами адміністратора, запускайте термінал або `.exe` від імені адміністратора.*

#### 4. Необов’язково: створення автономного `.exe` за допомогою PyInstaller

```bash
py -3.11 -m pip install pyinstaller
py -3.11 -m PyInstaller --noconsole --onefile --name JeraldAC --version-file version_info.txt --icon=files/jerald.ico --add-data "files/jerald.ico;files" --add-data "files/jerald.png;files" jerald_ac.py
```

---

### 📁 Структура проєкту

- `jerald_ac.py` — основний код, інтерфейс у стилі Windows 11, глобальна гаряча клавіша та цикл кліків.
- `requirements.txt` — залежності (`pynput`, `pillow`).
- `files/jerald.png` — банер над елементами керування.
- `files/jerald.ico` — іконка вікна, панелі завдань і `.exe`.
- `settings.json` — збережені параметри кліку, введення, гарячої клавіші та **Always on Top**; створюється автоматично поруч зі скриптом або `.exe`.
- `LICENSE` — ліцензія MIT.

---

## Русский

Лёгкий, быстрый и настраиваемый авто-кликер для Windows, написанный на Python с использованием `tkinter`, `pynput` и `Pillow`. **JeraldAC** выполнен в тёмной теме с синими акцентами в стиле Windows 11, стабильно работает как на Windows 10, так и на Windows 11, поддерживает глобальную горячую клавишу включения/выключения, режимы клика мышью и нажатия нескольких клавиш клавиатуры, настройку длительности удержания, режим **поверх всех окон** и автоматическое сохранение настроек.

---

### ✨ Основные возможности

- **Тёмный интерфейс в стиле Windows 11 (поддержка Windows 10 и 11):**
  * Тёмная цветовая палитра (`#1C1C1C` / `#252526`) с синими акцентными кнопками (`#0067C0`), кастомными радио-кнопками и чекбоксами.
  * Автоматическое центрирование окна по экрану при запуске и отображение иконки `files/jerald.ico` как в заголовке окна, так и на панели задач Windows (через `AppUserModelID`).
  * Отображение логотипа/изображения `files/jerald.png` по центру над элементами управления.
  * Кнопка запуска всегда остаётся видимой внизу окна; настройки можно плавно прокручивать колёсиком мыши.
- **Режим поверх всех окон (Always on Top):**
  * Галочка **Always on Top** позволяет удерживать окно кликера поверх остальных окон.
- **Настраиваемая глобальная горячая клавиша (`F6` по умолчанию):**
  * Мгновенное переключение кликера вкл/выкл из любого окна в системе.
  * Возможность переназначить клавишу запуска на любую другую клавишу клавиатуры прямо в интерфейсе через кнопку **Change Key**.
- **Три режима клика мышью:**
  * **Left Click Only (LMB)** — клики только левой кнопкой мыши.
  * **Right Click Only (RMB)** — клики только правой кнопкой мыши.
  * **Both Simultaneously (LMB + RMB)** — одновременное нажатие и отпускание обеих кнопок мыши (ЛКМ + ПКМ).
  * Нажмите **Pick point** и кликните по нужной точке экрана. Esc отменяет выбор, **Reset** возвращает клики по курсору. С декабря до конца февраля ❄ включает и выключает снег и белую тень внизу.
- **Режим клавиатуры и комбинированного ввода:**
  * Выберите режим ввода **Mouse Only**, **Keyboard Only** или **Mouse + Keyboard**.
  * Нажмите **Choose Keys**, одновременно зажмите нужные клавиши и отпустите их, чтобы сохранить набор.
  * В режиме **Mouse + Keyboard** отдельно выберите **Left Click Only**, **Right Click Only** или **Both Simultaneously** — эти кнопки мыши будут нажиматься вместе с выбранными клавишами.
- **Гибкая настройка периодичности:**
  * Задание интервала кликов в **секундах (`sec`)** и **миллисекундах (`ms`)** с защитным минимальным порогом (`5 мс`), чтобы интерфейс и перехват клавиш всегда оставались отзывчивыми.
- **Настройка длительности нажатия:**
  * Укажите, как долго удерживать кнопку мыши или клавишу, в **секундах (`sec`)** и **миллисекундах (`ms`)**. Указанный интервал остаётся паузой после отпускания каждого нажатия.
- **Автоматическое сохранение настроек:**
  * Интервал, длительность нажатия, режим ввода, выбранные кнопки мыши и клавиши, назначенная горячая клавиша и состояние **Always on Top** автоматически сохраняются в `settings.json` рядом со скриптом или `.exe` и восстанавливаются при следующем запуске.
- **Поля файла `settings.json`:**
  * `sec` и `ms` задают паузу после отпускания нажатых клавиш или кнопок. Например, `sec: "0"` и `ms: "100"` — пауза 100 мс; минимальный интервал — 5 мс.
  * `duration_sec` и `duration_ms` задают длительность удержания выбранных клавиш/кнопок. Например, `"0"` секунд и `"50"` миллисекунд — удержание 50 мс.
  * `input_mode`: `mouse` (только мышь), `keyboard` (только клавиатура) или `combined` (мышь и клавиатура). Поле `mode`: `left`, `right` или `both` — какие кнопки мыши использовать в режимах с мышью.
  * `keyboard_keys` — список выбранных клавиш в виде токенов, например `["Char.c", "Char.d"]`. `keyboard_key` оставлен для совместимости со старой настройкой одной клавиши; если есть `keyboard_keys`, используется список.
  * `hotkey` хранит глобальную клавишу или сочетание для запуска/остановки (например, `Key.f6`); `always_on_top` — логическое значение `true` или `false`.
  * Настройки сохраняются автоматически при изменении в приложении. Обычно меняйте их через интерфейс, а не вручную в файле.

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
- `settings.json` — сохранённые настройки интервала, длительности нажатия, режима ввода, кнопок мыши, клавиш, горячей клавиши и **Always on Top**, создаётся рядом со скриптом или `.exe` *(создаётся автоматически)*.
- `LICENSE` — файл лицензии MIT.