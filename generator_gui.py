"""
AI Batch Image Generator — GUI
Batch-generate images using OpenAI's GPT Image 1 model.
"""

import base64
import io
import json
import os
import platform
import subprocess
import sys
import threading
import time
from pathlib import Path
from tkinter import filedialog, messagebox
import tkinter as tk

import customtkinter as ctk

try:
    from openai import OpenAI
except ImportError:
    messagebox.showerror("Missing library", "Run: pip install openai")
    sys.exit(1)

try:
    from PIL import Image, ImageTk
except ImportError:
    messagebox.showerror("Missing library", "Run: pip install Pillow")
    sys.exit(1)


# ─── CONFIGURATION ───────────────────────────────────────────────────────────

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

STYLE_PRESETS = {
    "Dark Fantasy": (
        "dark fantasy RPG game sprite, dramatic lighting, detailed, "
        "consistent art style, dark moody atmosphere, high quality digital art, "
        "game asset, isolated on black background"
    ),
    "Pixel Art": (
        "pixel art game sprite, 16-bit style, retro RPG, "
        "clean pixels, consistent palette, game asset, "
        "isolated on transparent-like dark background"
    ),
    "Cartoon": (
        "cartoon style, vibrant colors, clean outlines, "
        "stylized 2D art, consistent art style, "
        "isolated on white background"
    ),
    "Anime": (
        "anime style, detailed shading, "
        "consistent anime art style, high quality, "
        "isolated on plain background"
    ),
    "Realistic": (
        "photorealistic, highly detailed, professional quality, "
        "studio lighting, sharp focus, isolated on clean background"
    ),
    "Watercolor": (
        "watercolor painting, soft edges, artistic brush strokes, "
        "vibrant yet subtle colors, white background"
    ),
    "Isometric": (
        "isometric 3D game art, clean lines, "
        "consistent top-left lighting, game asset style, "
        "isolated on plain background"
    ),
    "3D Render": (
        "3D rendered, physically based rendering, "
        "studio lighting, smooth surfaces, clean background"
    ),
    "Custom": "",
}

PROMPT_TEMPLATES = {
    "Enemy": (
        "{style}, enemy creature called '{name}', menacing and threatening, "
        "full body view, centered composition, suitable for enemy in RPG game"
    ),
    "Item": (
        "{style}, game item '{name}', iconic and clear, "
        "centered composition, suitable for inventory icon"
    ),
    "Boss": (
        "{style}, massive boss enemy called '{name}', extremely detailed, "
        "imposing and powerful, full body view, centered composition, "
        "boss monster"
    ),
    "NPC": (
        "{style}, NPC character called '{name}', friendly or neutral expression, "
        "full body view, centered composition, character design"
    ),
    "Character": (
        "{style}, character called '{name}', "
        "full body view, centered composition, detailed character design"
    ),
    "Environment": (
        "{style}, environment scene '{name}', "
        "wide atmospheric composition, detailed background art"
    ),
    "UI Element": (
        "{style}, UI element '{name}', "
        "clean design, interface style, icon or button"
    ),
    "Custom": "{style}, '{name}'",
}

COST_TABLE = {"low": 0.011, "medium": 0.042, "high": 0.167}

DEFAULT_NAMES = (
    "# Enter names — one per line\n"
    "# Lines starting with # are ignored\n"
    "# You can add a description after  #  (two spaces + hash)\n\n"
    "Fire Dragon\n"
    "Skeleton Archer\n"
    "Magic Sword  # glowing blue blade, ornate hilt\n"
    "Forest Goblin\n"
)


# ─── APPLICATION ─────────────────────────────────────────────────────────────

class GeneratorApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("AI Batch Image Generator  —  GPT Image 1")
        self.geometry("1150x860")
        self.minsize(950, 700)
        self.generation_active = False
        self._stop_flag = False
        self._ref_image_path: Path | None = None
        self._ref_photo = None
        self._build_ui()
        self._update_cost()
        self._sync_template_editor()

    # ── UI BUILD ──────────────────────────────────────────────────────────────

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(0, weight=1)
        self._build_left_panel()
        self._build_right_panel()

    def _build_left_panel(self):
        left = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(12, 6), pady=12)
        left.grid_rowconfigure(1, weight=2)
        left.grid_rowconfigure(4, weight=3)
        left.grid_columnconfigure(0, weight=1)

        # ── API Key ──
        api_frame = ctk.CTkFrame(left)
        api_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        api_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(api_frame, text="OpenAI API Key:", width=130, anchor="w"
                     ).grid(row=0, column=0, padx=(12, 6), pady=10)
        self.api_key_var = ctk.StringVar(value=os.environ.get("OPENAI_API_KEY", ""))
        self.api_entry = ctk.CTkEntry(api_frame, textvariable=self.api_key_var,
                                      placeholder_text="sk-proj-...", show="*")
        self.api_entry.grid(row=0, column=1, sticky="ew", padx=(0, 8), pady=10)
        self.show_key_btn = ctk.CTkButton(api_frame, text="Show", width=60,
                                          command=self._toggle_api_key)
        self.show_key_btn.grid(row=0, column=2, padx=(0, 12), pady=10)

        # ── Name list ──
        list_frame = ctk.CTkFrame(left)
        list_frame.grid(row=1, column=0, sticky="nsew", pady=(0, 8))
        list_frame.grid_rowconfigure(1, weight=1)
        list_frame.grid_columnconfigure(0, weight=1)

        list_header = ctk.CTkFrame(list_frame, fg_color="transparent")
        list_header.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        list_header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(list_header, text="Name List",
                     font=ctk.CTkFont(size=14, weight="bold"), anchor="w"
                     ).grid(row=0, column=0, sticky="w")

        btn_frame = ctk.CTkFrame(list_header, fg_color="transparent")
        btn_frame.grid(row=0, column=1)
        ctk.CTkButton(btn_frame, text="Load TXT", width=90, height=28,
                      command=self._load_txt).pack(side="left", padx=2)
        ctk.CTkButton(btn_frame, text="Load JSON", width=90, height=28,
                      command=self._load_json).pack(side="left", padx=2)
        ctk.CTkButton(btn_frame, text="Clear", width=70, height=28,
                      fg_color="#c0392b", hover_color="#922b21",
                      command=self._clear_list).pack(side="left", padx=2)

        self.list_text = ctk.CTkTextbox(
            list_frame, font=ctk.CTkFont(family="Consolas", size=13))
        self.list_text.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 10))
        self.list_text.insert("0.0", DEFAULT_NAMES)
        self.list_text.bind("<KeyRelease>", lambda e: self._update_cost())

        # ── Prompt editor ──
        prompt_frame = ctk.CTkFrame(left)
        prompt_frame.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        prompt_frame.grid_columnconfigure(0, weight=1)

        ph = ctk.CTkFrame(prompt_frame, fg_color="transparent")
        ph.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        ph.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(ph, text="Prompt",
                     font=ctk.CTkFont(size=14, weight="bold"), anchor="w"
                     ).grid(row=0, column=0, sticky="w")

        self.custom_prompt_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(ph, text="Custom prompt (bypasses templates)",
                        variable=self.custom_prompt_var,
                        command=self._toggle_custom_prompt
                        ).grid(row=0, column=1, padx=(8, 0))

        self.prompt_info = ctk.CTkLabel(
            prompt_frame,
            text="Editing template for selected type. "
                 "{name} = item name from list,  {style} = style preset.",
            font=ctk.CTkFont(size=11), text_color="gray", anchor="w", wraplength=480
        )
        self.prompt_info.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 4))

        self.prompt_text = ctk.CTkTextbox(
            prompt_frame, font=ctk.CTkFont(family="Consolas", size=12), height=80)
        self.prompt_text.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 6))

        pb = ctk.CTkFrame(prompt_frame, fg_color="transparent")
        pb.grid(row=3, column=0, sticky="ew", padx=12, pady=(0, 10))

        self.save_template_btn = ctk.CTkButton(
            pb, text="Save template", width=120, height=28,
            command=self._save_template)
        self.save_template_btn.pack(side="left", padx=(0, 6))

        self.reset_template_btn = ctk.CTkButton(
            pb, text="Reset to default", width=130, height=28,
            fg_color="#7f8c8d", hover_color="#626567",
            command=self._reset_template)
        self.reset_template_btn.pack(side="left", padx=(0, 6))

        ctk.CTkLabel(pb, text="Extra style:", anchor="w").pack(side="left", padx=(12, 4))
        self.style_extra_var = ctk.StringVar()
        ctk.CTkEntry(pb, textvariable=self.style_extra_var,
                     placeholder_text="e.g. top-down, no background, flat shading...", width=200
                     ).pack(side="left", fill="x", expand=True)

        # ── Reference image ──
        ref_frame = ctk.CTkFrame(left)
        ref_frame.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        ref_frame.grid_columnconfigure(0, weight=1)

        rh = ctk.CTkFrame(ref_frame, fg_color="transparent")
        rh.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        rh.grid_columnconfigure(1, weight=1)

        self.ref_active_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            rh, text="Style from reference image",
            font=ctk.CTkFont(size=14, weight="bold"),
            variable=self.ref_active_var,
            command=self._toggle_ref
        ).grid(row=0, column=0, sticky="w")

        self.ref_badge = ctk.CTkLabel(
            rh, text="DISABLED", font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#7f8c8d"
        )
        self.ref_badge.grid(row=0, column=1, sticky="e")

        ctk.CTkLabel(
            ref_frame,
            text="The model will match style, color palette and atmosphere of the reference image.\n"
                 "Use an existing asset from your project as a visual template.",
            font=ctk.CTkFont(size=11), text_color="gray", anchor="w", wraplength=480
        ).grid(row=1, column=0, sticky="w", padx=12, pady=(0, 6))

        ref_body = ctk.CTkFrame(ref_frame, fg_color="transparent")
        ref_body.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 10))
        ref_body.grid_columnconfigure(1, weight=1)

        self.ref_preview_frame = ctk.CTkFrame(
            ref_body, width=90, height=90, fg_color="#1e1e1e", corner_radius=8)
        self.ref_preview_frame.grid(row=0, column=0, padx=(0, 12), sticky="n")
        self.ref_preview_frame.grid_propagate(False)
        self.ref_preview_label = ctk.CTkLabel(
            self.ref_preview_frame, text="No\nimage",
            text_color="#555", font=ctk.CTkFont(size=11))
        self.ref_preview_label.place(relx=0.5, rely=0.5, anchor="center")

        ref_ctrl = ctk.CTkFrame(ref_body, fg_color="transparent")
        ref_ctrl.grid(row=0, column=1, sticky="ew")
        ref_ctrl.grid_columnconfigure(0, weight=1)

        self.ref_path_var = ctk.StringVar(value="")
        self.ref_entry = ctk.CTkEntry(
            ref_ctrl, textvariable=self.ref_path_var,
            placeholder_text="Path to reference image...",
            state="disabled")
        self.ref_entry.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        ref_btns = ctk.CTkFrame(ref_ctrl, fg_color="transparent")
        ref_btns.grid(row=1, column=0, sticky="w", pady=(0, 8))

        self.ref_choose_btn = ctk.CTkButton(
            ref_btns, text="Browse image...", width=140, height=30,
            state="disabled", command=self._choose_ref_image)
        self.ref_choose_btn.pack(side="left", padx=(0, 6))

        self.ref_remove_btn = ctk.CTkButton(
            ref_btns, text="Remove", width=70, height=30,
            fg_color="#7f8c8d", hover_color="#626567",
            state="disabled", command=self._remove_ref_image)
        self.ref_remove_btn.pack(side="left")

        strength_row = ctk.CTkFrame(ref_ctrl, fg_color="transparent")
        strength_row.grid(row=2, column=0, sticky="ew")
        strength_row.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(strength_row, text="Style strength:", width=100, anchor="w"
                     ).grid(row=0, column=0)
        self.ref_strength_var = ctk.IntVar(value=60)
        self.ref_strength_slider = ctk.CTkSlider(
            strength_row, from_=10, to=100, variable=self.ref_strength_var,
            number_of_steps=18, state="disabled",
            command=self._ref_strength_changed)
        self.ref_strength_slider.grid(row=0, column=1, sticky="ew", padx=(6, 8))
        self.ref_strength_label = ctk.CTkLabel(strength_row, text="60%", width=38, anchor="w")
        self.ref_strength_label.grid(row=0, column=2)

        # ── Log ──
        log_frame = ctk.CTkFrame(left)
        log_frame.grid(row=4, column=0, sticky="nsew")
        log_frame.grid_rowconfigure(1, weight=1)
        log_frame.grid_columnconfigure(0, weight=1)

        log_header = ctk.CTkFrame(log_frame, fg_color="transparent")
        log_header.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        log_header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(log_header, text="Log",
                     font=ctk.CTkFont(size=14, weight="bold"), anchor="w"
                     ).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(log_header, text="Clear log", width=80, height=26,
                      command=self._clear_log).grid(row=0, column=1)

        self.log_text = ctk.CTkTextbox(
            log_frame, font=ctk.CTkFont(family="Consolas", size=12), state="disabled")
        self.log_text.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 10))

    def _build_right_panel(self):
        right = ctk.CTkScrollableFrame(self, corner_radius=0, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 12), pady=12)
        right.grid_columnconfigure(0, weight=1)

        row = 0

        def section(label, r):
            ctk.CTkLabel(right, text=label, font=ctk.CTkFont(size=14, weight="bold"),
                         anchor="w").grid(row=r, column=0, sticky="w", pady=(16, 4))

        def labeled_row(parent, label, widget_fn, r, **kw):
            ctk.CTkLabel(parent, text=label, anchor="w", width=140
                         ).grid(row=r, column=0, sticky="w", padx=(12, 4), pady=5)
            w = widget_fn(parent, **kw)
            w.grid(row=r, column=1, sticky="ew", padx=(0, 12), pady=5)
            return w

        section("Settings", row); row += 1

        settings_frame = ctk.CTkFrame(right)
        settings_frame.grid(row=row, column=0, sticky="ew"); row += 1
        settings_frame.grid_columnconfigure(1, weight=1)

        self.type_var = ctk.StringVar(value="Enemy")
        labeled_row(settings_frame, "Asset type:", lambda p, **kw: ctk.CTkOptionMenu(
            p, variable=self.type_var, values=list(PROMPT_TEMPLATES.keys()),
            command=self._type_changed, **kw), 0)

        self.preset_var = ctk.StringVar(value="Dark Fantasy")
        labeled_row(settings_frame, "Style preset:", lambda p, **kw: ctk.CTkOptionMenu(
            p, variable=self.preset_var, values=list(STYLE_PRESETS.keys()),
            command=self._preset_changed, **kw), 1)

        self.size_var = ctk.StringVar(value="1024x1024")
        labeled_row(settings_frame, "Image size:", lambda p, **kw: ctk.CTkOptionMenu(
            p, variable=self.size_var,
            values=["1024x1024", "1024x1536", "1536x1024"], **kw), 2)

        self.quality_var = ctk.StringVar(value="medium")
        labeled_row(settings_frame, "API quality:", lambda p, **kw: ctk.CTkOptionMenu(
            p, variable=self.quality_var, values=["low", "medium", "high"],
            command=lambda v: self._update_cost(), **kw), 3)

        ctk.CTkLabel(settings_frame, text="WebP quality:", anchor="w", width=140
                     ).grid(row=4, column=0, sticky="w", padx=(12, 4), pady=5)
        webp_row = ctk.CTkFrame(settings_frame, fg_color="transparent")
        webp_row.grid(row=4, column=1, sticky="ew", padx=(0, 12), pady=5)
        webp_row.grid_columnconfigure(0, weight=1)
        self.webp_var = ctk.IntVar(value=85)
        ctk.CTkSlider(webp_row, from_=50, to=100, variable=self.webp_var,
                      number_of_steps=50, command=self._webp_quality_changed
                      ).grid(row=0, column=0, sticky="ew")
        self.webp_label = ctk.CTkLabel(webp_row, text="85", width=30, anchor="e")
        self.webp_label.grid(row=0, column=1, padx=(6, 0))

        ctk.CTkLabel(settings_frame, text="Delay between\nrequests (s):", anchor="w", width=140
                     ).grid(row=5, column=0, sticky="w", padx=(12, 4), pady=5)
        self.delay_var = ctk.DoubleVar(value=1.5)
        ctk.CTkEntry(settings_frame, textvariable=self.delay_var, width=80
                     ).grid(row=5, column=1, sticky="w", padx=(0, 12), pady=5)

        self.skip_existing_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(settings_frame, text="Skip existing files",
                        variable=self.skip_existing_var
                        ).grid(row=6, column=0, columnspan=2, sticky="w", padx=12, pady=8)

        # ── Output folder ──
        section("Output Folder", row); row += 1

        folder_frame = ctk.CTkFrame(right)
        folder_frame.grid(row=row, column=0, sticky="ew"); row += 1
        folder_frame.grid_columnconfigure(0, weight=1)

        self.folder_var = ctk.StringVar(value=str(Path.cwd() / "output"))
        ctk.CTkEntry(folder_frame, textvariable=self.folder_var
                     ).grid(row=0, column=0, sticky="ew", padx=(12, 6), pady=10)
        ctk.CTkButton(folder_frame, text="Browse...", width=80,
                      command=self._choose_folder
                      ).grid(row=0, column=1, padx=(0, 12), pady=10)

        # ── Cost estimate ──
        section("Estimated Cost", row); row += 1

        cost_frame = ctk.CTkFrame(right)
        cost_frame.grid(row=row, column=0, sticky="ew"); row += 1
        self.cost_label = ctk.CTkLabel(cost_frame,
            text="— items  ×  $—  =  ~$—", font=ctk.CTkFont(size=13), anchor="w")
        self.cost_label.grid(row=0, column=0, sticky="w", padx=12, pady=12)

        # ── Progress ──
        section("Progress", row); row += 1

        prog_frame = ctk.CTkFrame(right)
        prog_frame.grid(row=row, column=0, sticky="ew"); row += 1
        prog_frame.grid_columnconfigure(0, weight=1)

        self.progress_bar = ctk.CTkProgressBar(prog_frame)
        self.progress_bar.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 4))
        self.progress_bar.set(0)
        self.progress_label = ctk.CTkLabel(prog_frame, text="Ready", anchor="w")
        self.progress_label.grid(row=1, column=0, sticky="w", padx=12, pady=(0, 12))

        # ── Actions ──
        section("Actions", row); row += 1

        actions_frame = ctk.CTkFrame(right, fg_color="transparent")
        actions_frame.grid(row=row, column=0, sticky="ew"); row += 1

        ctk.CTkButton(actions_frame, text="Dry Run (no API calls / cost preview)",
                      height=38, fg_color="#2e86c1", hover_color="#1a5276",
                      command=self._dry_run).pack(fill="x", pady=3)

        self.start_btn = ctk.CTkButton(
            actions_frame, text="▶  START — Generate Images",
            height=48, font=ctk.CTkFont(size=15, weight="bold"),
            fg_color="#1e8449", hover_color="#145a32",
            command=self._start_generation)
        self.start_btn.pack(fill="x", pady=3)

        self.stop_btn = ctk.CTkButton(
            actions_frame, text="■  STOP",
            height=38, fg_color="#c0392b", hover_color="#922b21",
            state="disabled", command=self._stop_generation)
        self.stop_btn.pack(fill="x", pady=3)

        ctk.CTkButton(actions_frame, text="Open Output Folder",
                      height=36, fg_color="#7d3c98", hover_color="#6c3483",
                      command=self._open_folder).pack(fill="x", pady=3)

    # ── REFERENCE IMAGE ───────────────────────────────────────────────────────

    def _toggle_ref(self):
        active = self.ref_active_var.get()
        state = "normal" if active else "disabled"
        self.ref_choose_btn.configure(state=state)
        self.ref_remove_btn.configure(state=state)
        self.ref_strength_slider.configure(state=state)
        self.ref_entry.configure(state=state)
        self.ref_badge.configure(
            text="ACTIVE" if active else "DISABLED",
            text_color="#2ecc71" if active else "#7f8c8d"
        )

    def _choose_ref_image(self):
        path = filedialog.askopenfilename(
            title="Choose reference image",
            filetypes=[
                ("Images", "*.png *.jpg *.jpeg *.webp *.bmp *.gif"),
                ("All files", "*.*")
            ]
        )
        if not path:
            return
        self._ref_image_path = Path(path)
        self.ref_path_var.set(path)
        self._update_ref_preview(path)

    def _update_ref_preview(self, path: str):
        try:
            img = Image.open(path)
            self._ref_photo = ctk.CTkImage(light_image=img, dark_image=img, size=(86, 86))
            self.ref_preview_label.configure(image=self._ref_photo, text="")
        except Exception:
            self.ref_preview_label.configure(image=None, text="Load\nerror")

    def _remove_ref_image(self):
        self._ref_image_path = None
        self.ref_path_var.set("")
        self._ref_photo = None
        self.ref_preview_label.configure(image=None, text="No\nimage")

    def _ref_strength_changed(self, val):
        self.ref_strength_label.configure(text=f"{int(val)}%")

    # ── PROMPT LOGIC ──────────────────────────────────────────────────────────

    def _sync_template_editor(self):
        if self.custom_prompt_var.get():
            return
        asset_type = self.type_var.get()
        self.prompt_text.delete("0.0", "end")
        self.prompt_text.insert("0.0", PROMPT_TEMPLATES.get(asset_type, ""))

    def _type_changed(self, val):
        self._sync_template_editor()
        self._update_cost()

    def _preset_changed(self, val):
        self._update_cost()

    def _toggle_custom_prompt(self):
        custom = self.custom_prompt_var.get()
        if custom:
            self.prompt_info.configure(
                text="Custom mode: write any prompt. "
                     "{name} = item name from list,  {style} = selected style preset.")
            self.save_template_btn.configure(state="disabled")
            self.reset_template_btn.configure(state="disabled")
            self.prompt_text.delete("0.0", "end")
            self.prompt_text.insert("0.0",
                "{style}, a character called '{name}', full body, white background")
        else:
            self.prompt_info.configure(
                text="Editing template for selected type. "
                     "{name} = item name from list,  {style} = style preset.")
            self.save_template_btn.configure(state="normal")
            self.reset_template_btn.configure(state="normal")
            self._sync_template_editor()

    def _save_template(self):
        asset_type = self.type_var.get()
        new_template = self.prompt_text.get("0.0", "end").strip()
        if not new_template:
            messagebox.showwarning("Empty prompt", "Enter template content before saving.")
            return
        PROMPT_TEMPLATES[asset_type] = new_template
        self._log(f"Template '{asset_type}' updated.", "green")

    def _reset_template(self):
        defaults = {
            "Enemy": (
                "{style}, enemy creature called '{name}', menacing and threatening, "
                "full body view, centered composition, suitable for enemy in RPG game"
            ),
            "Item": (
                "{style}, game item '{name}', iconic and clear, "
                "centered composition, suitable for inventory icon"
            ),
            "Boss": (
                "{style}, massive boss enemy called '{name}', extremely detailed, "
                "imposing and powerful, full body view, centered composition, boss monster"
            ),
            "NPC": (
                "{style}, NPC character called '{name}', friendly or neutral expression, "
                "full body view, centered composition, character design"
            ),
            "Character": (
                "{style}, character called '{name}', "
                "full body view, centered composition, detailed character design"
            ),
            "Environment": (
                "{style}, environment scene '{name}', "
                "wide atmospheric composition, detailed background art"
            ),
            "UI Element": (
                "{style}, UI element '{name}', "
                "clean design, interface style, icon or button"
            ),
            "Custom": "{style}, '{name}'",
        }
        asset_type = self.type_var.get()
        PROMPT_TEMPLATES[asset_type] = defaults.get(asset_type, "")
        self._sync_template_editor()
        self._log(f"Template '{asset_type}' reset to default.", "yellow")

    # ── HELPERS ───────────────────────────────────────────────────────────────

    def _log(self, text: str, color: str = None):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", text + "\n")
        if color:
            start = self.log_text.index("end - 2 lines linestart")
            end = self.log_text.index("end - 1 chars")
            self.log_text.tag_add(color, start, end)
            self.log_text.tag_config("green", foreground="#2ecc71")
            self.log_text.tag_config("red", foreground="#e74c3c")
            self.log_text.tag_config("yellow", foreground="#f39c12")
            self.log_text.tag_config("blue", foreground="#3498db")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("0.0", "end")
        self.log_text.configure(state="disabled")

    def _toggle_api_key(self):
        if self.api_entry.cget("show") == "*":
            self.api_entry.configure(show="")
            self.show_key_btn.configure(text="Hide")
        else:
            self.api_entry.configure(show="*")
            self.show_key_btn.configure(text="Show")

    def _webp_quality_changed(self, val):
        self.webp_label.configure(text=str(int(val)))

    def _choose_folder(self):
        folder = filedialog.askdirectory(title="Choose output folder")
        if folder:
            self.folder_var.set(folder)

    def _open_folder(self):
        folder = Path(self.folder_var.get())
        folder.mkdir(parents=True, exist_ok=True)
        system = platform.system()
        try:
            if system == "Windows":
                os.startfile(str(folder))
            elif system == "Darwin":
                subprocess.Popen(["open", str(folder)])
            else:
                subprocess.Popen(["xdg-open", str(folder)])
        except Exception as e:
            self._log(f"Could not open folder: {e}", "yellow")

    def _clear_list(self):
        self.list_text.delete("0.0", "end")
        self._update_cost()

    def _load_txt(self):
        path = filedialog.askopenfilename(
            title="Choose TXT file",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if path:
            with open(path, encoding="utf-8") as f:
                self.list_text.delete("0.0", "end")
                self.list_text.insert("0.0", f.read())
            self._update_cost()

    def _load_json(self):
        path = filedialog.askopenfilename(
            title="Choose JSON file",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            lines = []
            for entry in data:
                if isinstance(entry, str):
                    lines.append(entry)
                elif isinstance(entry, dict):
                    name = entry.get("name", entry.get("nazwa", ""))
                    desc = entry.get("description", entry.get("opis", ""))
                    lines.append(f"{name}  # {desc}" if desc else name)
            self.list_text.delete("0.0", "end")
            self.list_text.insert("0.0", "\n".join(lines))
            self._update_cost()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load JSON:\n{e}")

    def _get_list(self) -> list[dict]:
        items = []
        for line in self.list_text.get("0.0", "end").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "  #" in line:
                name, desc = line.split("  #", 1)
                items.append({"name": name.strip(), "desc": desc.strip()})
            else:
                items.append({"name": line, "desc": ""})
        return items

    def _update_cost(self, *_):
        n = len(self._get_list())
        cost = COST_TABLE.get(self.quality_var.get(), 0.042)
        self.cost_label.configure(
            text=f"{n} items  ×  ${cost:.3f}  =  ~${n * cost:.2f} USD")

    def _build_prompt(self, name: str, desc: str) -> str:
        preset = self.preset_var.get()
        style_extra = self.style_extra_var.get().strip()

        if preset == "Custom":
            style = style_extra
        else:
            style = STYLE_PRESETS.get(preset, "")
            if style_extra:
                style = f"{style}, {style_extra}"

        if self.ref_active_var.get() and self._ref_image_path:
            strength = int(self.ref_strength_var.get())
            if strength >= 80:
                style = f"{style}, closely matching the style, colors and atmosphere of the reference image"
            elif strength >= 50:
                style = f"{style}, inspired by the style and color palette of the reference image"
            else:
                style = f"{style}, loosely inspired by the reference image style"

        template = self.prompt_text.get("0.0", "end").strip()
        if not template:
            asset_type = self.type_var.get()
            template = PROMPT_TEMPLATES.get(asset_type, "{style}, '{name}'")

        prompt = template.format(style=style, name=name)
        if desc and "{desc}" not in template:
            prompt += f", {desc}"
        return prompt

    def _name_to_filename(self, name: str) -> str:
        for ch in ' /\\:*?"<>|':
            name = name.replace(ch, "_")
        return name.lower()

    # ── DRY RUN ───────────────────────────────────────────────────────────────

    def _dry_run(self):
        items = self._get_list()
        if not items:
            messagebox.showwarning("Empty list", "Enter names in the list field.")
            return
        self._clear_log()
        self._log("=== DRY RUN — no API calls made ===\n", "blue")

        use_ref = self.ref_active_var.get() and self._ref_image_path
        api_mode = "images.edit (with reference image)" if use_ref else "images.generate"
        self._log(f"API mode: {api_mode}", "yellow")
        if use_ref:
            self._log(f"Reference: {self._ref_image_path}", "yellow")
            self._log(f"Style strength: {self.ref_strength_var.get()}%\n", "yellow")

        folder = Path(self.folder_var.get())
        for i, item in enumerate(items, 1):
            prompt = self._build_prompt(item["name"], item["desc"])
            filename = self._name_to_filename(item["name"]) + ".webp"
            self._log(f"[{i:3}/{len(items)}] {item['name']}")
            self._log(f"         File:   {folder / filename}")
            self._log(f"         Prompt: {prompt[:120]}...")

        n = len(items)
        cost = COST_TABLE.get(self.quality_var.get(), 0.042)
        self._log(f"\nEstimated cost: {n} × ${cost:.3f} = ~${n * cost:.2f} USD", "yellow")

    # ── GENERATION ────────────────────────────────────────────────────────────

    def _start_generation(self):
        api_key = self.api_key_var.get().strip()
        if not api_key:
            messagebox.showerror("Missing API key", "Enter your OpenAI API key.")
            return
        items = self._get_list()
        if not items:
            messagebox.showwarning("Empty list", "Enter names in the list field.")
            return
        if self.ref_active_var.get() and not self._ref_image_path:
            messagebox.showwarning("No reference image",
                "Reference image is enabled but no file was selected.")
            return

        self.generation_active = True
        self._stop_flag = False
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.progress_bar.set(0)
        self.progress_label.configure(text="Generating...")
        self._clear_log()

        threading.Thread(
            target=self._generate_all, args=(api_key, items), daemon=True
        ).start()

    def _stop_generation(self):
        self._stop_flag = True
        self._log("Stopping after current image...", "yellow")

    def _generate_image(self, client: OpenAI, prompt: str) -> bytes:
        size = self.size_var.get()
        quality = self.quality_var.get()
        use_ref = self.ref_active_var.get() and self._ref_image_path

        if use_ref:
            tmp_path = Path(self._ref_image_path).parent / "_ref_tmp.png"
            img_ref = Image.open(self._ref_image_path).convert("RGBA")
            img_ref.save(tmp_path, format="PNG")

            with open(tmp_path, "rb") as f:
                response = client.images.edit(
                    model="gpt-image-1",
                    image=f,
                    prompt=prompt,
                    size=size,
                    quality=quality,
                    n=1,
                )
            try:
                tmp_path.unlink()
            except Exception:
                pass
        else:
            response = client.images.generate(
                model="gpt-image-1",
                prompt=prompt,
                size=size,
                quality=quality,
                n=1,
            )

        b64 = response.data[0].b64_json
        return base64.b64decode(b64)

    def _generate_all(self, api_key: str, items: list[dict]):
        client = OpenAI(api_key=api_key)
        folder = Path(self.folder_var.get())
        folder.mkdir(parents=True, exist_ok=True)
        webp_quality = int(self.webp_var.get())
        delay = float(self.delay_var.get())
        skip_existing = self.skip_existing_var.get()
        use_ref = self.ref_active_var.get() and self._ref_image_path

        success = errors = skipped = 0
        n = len(items)

        self._log(f"Output folder: {folder}", "blue")
        ref_info = f"with reference ({self._ref_image_path.name}, {self.ref_strength_var.get()}%)" if use_ref else "no reference"
        self._log(f"Generating {n} images — {ref_info}\n")

        for i, item in enumerate(items, 1):
            if self._stop_flag:
                self._log("Stopped by user.", "yellow")
                break

            name = item["name"]
            filename = self._name_to_filename(name) + ".webp"
            filepath = folder / filename

            self.after(0, lambda p=i/n, l=f"[{i}/{n}] {name}": self._set_progress(p, l))

            if skip_existing and filepath.exists() and filepath.stat().st_size > 1024:
                self._log(f"[{i:3}/{n}] {name}  →  SKIPPED ({filepath.stat().st_size // 1024} KB)", "yellow")
                skipped += 1
                continue

            prompt = self._build_prompt(name, item["desc"])
            self._log(f"[{i:3}/{n}] {name}  →  generating...")

            try:
                png_data = self._generate_image(client, prompt)
                img = Image.open(io.BytesIO(png_data))
                img.save(filepath, "WEBP", quality=webp_quality, method=6)
                kb = filepath.stat().st_size // 1024
                self._log(f"[{i:3}/{n}] {name}  →  OK  ({kb} KB)", "green")
                success += 1
            except Exception as e:
                import traceback
                self._log(f"[{i:3}/{n}] {name}  →  ERROR: {e}", "red")
                self._log(f"         Details: {traceback.format_exc().splitlines()[-2]}", "red")
                errors += 1

            if i < n and not self._stop_flag:
                time.sleep(delay)

        self._log(
            f"\n{'='*40}\nDone!\n"
            f"  Generated: {success}\n"
            f"  Skipped:   {skipped}\n"
            f"  Errors:    {errors}\n",
            "blue" if errors == 0 else "yellow"
        )
        self.after(0, self._generation_done, success, errors)

    def _set_progress(self, value: float, text: str):
        self.progress_bar.set(value)
        self.progress_label.configure(text=text)

    def _generation_done(self, success: int, errors: int):
        self.generation_active = False
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.progress_bar.set(1.0)
        self.progress_label.configure(
            text=f"Done! Generated: {success}" + (f"  |  Errors: {errors}" if errors else ""))
        if errors == 0 and success > 0:
            messagebox.showinfo("Done!", f"Successfully generated {success} images.")


# ─── ENTRY POINT ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = GeneratorApp()
    app.mainloop()
