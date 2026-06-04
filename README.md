# AI Batch Image Generator

A desktop GUI tool for batch-generating images using OpenAI's **GPT Image 1** model. Designed to minimize manual work when creating large sets of AI-generated images — game assets, illustrations, icons, concept art, and more.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![OpenAI](https://img.shields.io/badge/API-GPT--Image--1-green)

![Screenshot](screenshot.webp)

---

## What it does

You provide a list of names (e.g. `Fire Dragon`, `Magic Sword`, `Forest Goblin`) and the tool automatically:

- Builds a descriptive prompt for each item using your chosen style preset and asset type template
- Calls the OpenAI GPT Image 1 API for each item
- Saves the result as a compressed WebP file
- Shows real-time progress and a cost estimate before you spend anything

Typical use cases:
- **Game development** — enemy sprites, items, NPCs, bosses, UI icons, environment tiles
- **Concept art** — character sheets, prop sheets, environment sketches
- **Illustrations** — batch generation of themed artwork
- **Prototyping** — quickly generating visual placeholders

---

## Requirements

- Python **3.10** or newer
- An [OpenAI API key](https://platform.openai.com/api-keys) with access to `gpt-image-1`

Install dependencies:

```bash
pip install openai customtkinter Pillow
```

---

## Running the app

```bash
python generator_gui.py
```

Or set your API key as an environment variable so the field is pre-filled:

```bash
# Linux / macOS
export OPENAI_API_KEY="sk-proj-..."
python generator_gui.py

# Windows (PowerShell)
$env:OPENAI_API_KEY="sk-proj-..."
python generator_gui.py
```

---

## How to use

### 1. Enter your API key
Paste your OpenAI API key in the field at the top. Click **Show** to reveal it.

### 2. Build your name list
Enter one name per line in the **Name List** box. You can:

- Add an optional description after `  #` (two spaces + hash):
  ```
  Magic Sword  # glowing blue blade, ornate hilt
  Forest Goblin
  Fire Dragon  # breathes purple flame
  ```
- Load from a **TXT file** (one name per line, `#` comments ignored)
- Load from a **JSON file** — supported formats:
  ```json
  ["Fire Dragon", "Ice Golem", "Shadow Thief"]
  ```
  ```json
  [
    {"name": "Fire Dragon", "description": "breathes purple flame"},
    {"name": "Ice Golem"}
  ]
  ```

### 3. Configure settings

| Setting | Description |
|---|---|
| **Asset type** | Template category: Enemy, Item, Boss, NPC, Character, Environment, UI Element, Custom |
| **Style preset** | Visual style applied to all images |
| **Image size** | `1024x1024`, `1024x1536` (portrait), `1536x1024` (landscape) |
| **API quality** | `low` / `medium` / `high` — affects detail and cost |
| **WebP quality** | Compression level for saved files (50–100) |
| **Delay between requests** | Seconds to wait between API calls (default 1.5s) |
| **Skip existing files** | Don't re-generate images that already exist |

### 4. Choose a style preset

| Preset | Description |
|---|---|
| Dark Fantasy | Dark RPG atmosphere, dramatic lighting, black background |
| Pixel Art | 16-bit retro game sprite style |
| Cartoon | Vibrant colors, clean outlines, 2D art |
| Anime | Anime shading and style |
| Realistic | Photorealistic, studio lighting |
| Watercolor | Soft painted look, white background |
| Isometric | Isometric 3D game art style |
| 3D Render | PBR 3D rendered appearance |
| Custom | Write your own style description in the **Extra style** field |

Use the **Extra style** field to add details to any preset, e.g.: `top-down view`, `no background`, `flat shading`, `64x64 pixels`.

### 5. Customize the prompt template
The **Prompt** panel shows the template being used for the selected asset type. You can edit it directly — changes apply to the current session.

Available placeholders:
- `{name}` — replaced with the item name from your list
- `{style}` — replaced with the full style preset text
- `{desc}` — replaced with the optional description (if present in the list)

Click **Save template** to keep your edits for the session, or **Reset to default** to restore the original.

Enable **Custom prompt (bypasses templates)** to write a completely free-form prompt.

### 6. Reference image (optional)
Enable **Style from reference image** and select an existing image (PNG, JPG, WebP, etc.) to guide the visual style of all generated images.

Use the **Style strength** slider to control how closely the output matches the reference:
- **80–100%** — closely matches the reference style, colors, and atmosphere
- **50–79%** — inspired by the reference
- **10–49%** — loosely inspired

### 7. Dry Run
Click **Dry Run** to preview all prompts and filenames without making any API calls. It also shows the estimated total cost — useful before committing to a large batch.

### 8. Generate
Click **▶ START** to begin generating. You can click **■ STOP** to stop after the current image finishes.

Generated images are saved as `.webp` files in the output folder. Filenames are derived from the item names (lowercase, spaces replaced with underscores).

Click **Open Output Folder** to open the output directory in your file explorer.

---

## Cost reference

Prices per image (as of 2025):

| Quality | Price |
|---|---|
| low | $0.011 |
| medium | $0.042 |
| high | $0.167 |

The **Estimated Cost** panel updates automatically as you change the list or quality setting.

---

## Input file formats

### TXT
Plain text, one name per line. Lines starting with `#` are comments. Add a description with `  #` (two spaces + hash):

```
# Enemy list for Forest Zone
Goblin Scout
Goblin Warrior  # wielding a rusty axe
Forest Troll  # massive, covered in moss
# Boss
Ancient Tree Spirit
```

### JSON
Array of strings or objects:

```json
[
  "Goblin Scout",
  {"name": "Forest Troll", "description": "massive, covered in moss"},
  {"name": "Ancient Tree Spirit"}
]
```

---

## Tips

- Use **Dry Run** before every new batch to check prompts and cost.
- Enable **Skip existing files** when resuming an interrupted batch.
- Keep the delay at 1.5s or higher to stay within API rate limits.
- The **Extra style** field is a quick way to add consistent details across all images without editing the template (e.g. `transparent background`, `white background`, `top-down`).
- For a consistent art style across a project, use the same preset and optionally a reference image from your existing assets.
