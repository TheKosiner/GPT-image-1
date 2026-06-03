"""
Generator Obrazow Gry - GUI
Interfejs graficzny do generowania obrazow przez GPT Image 1
"""

import base64
import io
import json
import os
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
    messagebox.showerror("Brak biblioteki", "Uruchom: pip install openai")
    sys.exit(1)

try:
    from PIL import Image, ImageTk
except ImportError:
    messagebox.showerror("Brak biblioteki", "Uruchom: pip install Pillow")
    sys.exit(1)


# ─── KONFIGURACJA ────────────────────────────────────────────────────────────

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
        "cartoon game character, vibrant colors, clean outlines, "
        "stylized 2D art, consistent game art style, "
        "game asset, isolated on white background"
    ),
    "Anime": (
        "anime style game character, detailed shading, "
        "consistent anime art style, high quality, "
        "game asset, isolated on plain background"
    ),
    "Wlasny": "",
}

PROMPT_TEMPLATES = {
    "Przeciwnik": (
        "{styl}, enemy creature called '{nazwa}', menacing and threatening, "
        "full body view, centered composition, suitable for enemy in RPG game"
    ),
    "Item": (
        "{styl}, game item '{nazwa}', iconic and clear, "
        "centered composition, suitable for inventory icon in RPG game"
    ),
    "Boss": (
        "{styl}, massive boss enemy called '{nazwa}', extremely detailed, "
        "imposing and powerful, full body view, centered composition, "
        "boss monster for RPG game"
    ),
    "NPC": (
        "{styl}, NPC character called '{nazwa}', friendly or neutral expression, "
        "full body view, centered composition, RPG game character"
    ),
}

KOSZT = {"low": 0.011, "medium": 0.042, "high": 0.167}


# ─── APLIKACJA ───────────────────────────────────────────────────────────────

class GeneratorApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Generator Obrazow Gry  —  GPT Image 1")
        self.geometry("1150x860")
        self.minsize(950, 700)
        self.generowanie_aktywne = False
        self._stop_flag = False
        self._ref_image_path: Path | None = None
        self._ref_photo = None  # trzymamy referencję żeby GC nie usunął
        self._build_ui()
        self._aktualizuj_koszt()
        self._sync_template_editor()

    # ── BUDOWANIE UI ──────────────────────────────────────────────────────────

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(0, weight=1)
        self._build_lewa_kolumna()
        self._build_prawa_kolumna()

    def _build_lewa_kolumna(self):
        lewa = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        lewa.grid(row=0, column=0, sticky="nsew", padx=(12, 6), pady=12)
        lewa.grid_rowconfigure(1, weight=2)  # lista
        lewa.grid_rowconfigure(4, weight=3)  # log
        lewa.grid_columnconfigure(0, weight=1)

        # ── Klucz API ──
        api_frame = ctk.CTkFrame(lewa)
        api_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        api_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(api_frame, text="OpenAI API Key:", width=120, anchor="w"
                     ).grid(row=0, column=0, padx=(12, 6), pady=10)
        self.api_key_var = ctk.StringVar(value=os.environ.get("OPENAI_API_KEY", ""))
        self.api_entry = ctk.CTkEntry(api_frame, textvariable=self.api_key_var,
                                      placeholder_text="sk-proj-...", show="*")
        self.api_entry.grid(row=0, column=1, sticky="ew", padx=(0, 8), pady=10)
        self.pokaz_key_btn = ctk.CTkButton(api_frame, text="Pokaz", width=60,
                                           command=self._toggle_api_key)
        self.pokaz_key_btn.grid(row=0, column=2, padx=(0, 12), pady=10)

        # ── Lista nazw ──
        lista_frame = ctk.CTkFrame(lewa)
        lista_frame.grid(row=1, column=0, sticky="nsew", pady=(0, 8))
        lista_frame.grid_rowconfigure(1, weight=1)
        lista_frame.grid_columnconfigure(0, weight=1)

        naglowek = ctk.CTkFrame(lista_frame, fg_color="transparent")
        naglowek.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        naglowek.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(naglowek, text="Lista nazw",
                     font=ctk.CTkFont(size=14, weight="bold"), anchor="w"
                     ).grid(row=0, column=0, sticky="w")

        btn_frame = ctk.CTkFrame(naglowek, fg_color="transparent")
        btn_frame.grid(row=0, column=1)
        ctk.CTkButton(btn_frame, text="Wczytaj TXT", width=100, height=28,
                      command=self._wczytaj_txt).pack(side="left", padx=2)
        ctk.CTkButton(btn_frame, text="Wczytaj JSON", width=100, height=28,
                      command=self._wczytaj_json).pack(side="left", padx=2)
        ctk.CTkButton(btn_frame, text="Wyczysc", width=80, height=28,
                      fg_color="#c0392b", hover_color="#922b21",
                      command=self._wyczysc_liste).pack(side="left", padx=2)

        self.lista_text = ctk.CTkTextbox(
            lista_frame, font=ctk.CTkFont(family="Consolas", size=13))
        self.lista_text.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 10))
        self.lista_text.insert("0.0",
            "# Wpisz nazwy — jedna per linia\n"
            "# Linie z # sa ignorowane\n\n"
            "Goblin Wojownik\n"
            "Szkielet Lukarz\n"
            "Smok Ognia\n"
        )
        self.lista_text.bind("<KeyRelease>", lambda e: self._aktualizuj_koszt())

        # ── Edytor promptu ──
        prompt_frame = ctk.CTkFrame(lewa)
        prompt_frame.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        prompt_frame.grid_columnconfigure(0, weight=1)

        ph = ctk.CTkFrame(prompt_frame, fg_color="transparent")
        ph.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        ph.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(ph, text="Prompt",
                     font=ctk.CTkFont(size=14, weight="bold"), anchor="w"
                     ).grid(row=0, column=0, sticky="w")

        self.wlasny_prompt_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(ph, text="Własny prompt (omija templaty)",
                        variable=self.wlasny_prompt_var,
                        command=self._przelacz_tryb_promptu
                        ).grid(row=0, column=1, padx=(8, 0))

        self.prompt_info = ctk.CTkLabel(
            prompt_frame,
            text="Edytujesz template dla wybranego typu. "
                 "{nazwa} = nazwa z listy,  {styl} = preset stylu.",
            font=ctk.CTkFont(size=11), text_color="gray", anchor="w", wraplength=480
        )
        self.prompt_info.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 4))

        self.prompt_text = ctk.CTkTextbox(
            prompt_frame, font=ctk.CTkFont(family="Consolas", size=12), height=80)
        self.prompt_text.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 6))

        pb = ctk.CTkFrame(prompt_frame, fg_color="transparent")
        pb.grid(row=3, column=0, sticky="ew", padx=12, pady=(0, 10))

        self.zapisz_template_btn = ctk.CTkButton(
            pb, text="Zapisz template", width=130, height=28,
            command=self._zapisz_template)
        self.zapisz_template_btn.pack(side="left", padx=(0, 6))

        self.reset_template_btn = ctk.CTkButton(
            pb, text="Resetuj do domyślnego", width=160, height=28,
            fg_color="#7f8c8d", hover_color="#626567",
            command=self._reset_template)
        self.reset_template_btn.pack(side="left", padx=(0, 6))

        ctk.CTkLabel(pb, text="Styl extra:", anchor="w").pack(side="left", padx=(12, 4))
        self.styl_extra_var = ctk.StringVar()
        ctk.CTkEntry(pb, textvariable=self.styl_extra_var,
                     placeholder_text="np. top-down, no background...", width=200
                     ).pack(side="left", fill="x", expand=True)

        # ── Obraz referencyjny ──
        ref_frame = ctk.CTkFrame(lewa)
        ref_frame.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        ref_frame.grid_columnconfigure(0, weight=1)

        # Nagłówek z checkboxem
        rh = ctk.CTkFrame(ref_frame, fg_color="transparent")
        rh.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        rh.grid_columnconfigure(1, weight=1)

        self.ref_aktywny_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            rh, text="Styl na podstawie obrazu referencyjnego",
            font=ctk.CTkFont(size=14, weight="bold"),
            variable=self.ref_aktywny_var,
            command=self._przelacz_ref
        ).grid(row=0, column=0, sticky="w")

        self.ref_badge = ctk.CTkLabel(
            rh, text="WYŁĄCZONE", font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#7f8c8d"
        )
        self.ref_badge.grid(row=0, column=1, sticky="e")

        ctk.CTkLabel(
            ref_frame,
            text="Model dopasuje styl, kolorystykę i klimat do podanego obrazu.\n"
                 "Użyj istniejącego assetu ze swojej gry jako wzorca.",
            font=ctk.CTkFont(size=11), text_color="gray", anchor="w", wraplength=480
        ).grid(row=1, column=0, sticky="w", padx=12, pady=(0, 6))

        # Zawartość ref — podgląd + kontrolki
        ref_body = ctk.CTkFrame(ref_frame, fg_color="transparent")
        ref_body.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 10))
        ref_body.grid_columnconfigure(1, weight=1)

        # Miniatura podglądu
        self.ref_podglad_frame = ctk.CTkFrame(
            ref_body, width=90, height=90, fg_color="#1e1e1e", corner_radius=8)
        self.ref_podglad_frame.grid(row=0, column=0, padx=(0, 12), sticky="n")
        self.ref_podglad_frame.grid_propagate(False)
        self.ref_podglad_label = ctk.CTkLabel(
            self.ref_podglad_frame, text="Brak\nobrazu",
            text_color="#555", font=ctk.CTkFont(size=11))
        self.ref_podglad_label.place(relx=0.5, rely=0.5, anchor="center")

        # Prawa część — ścieżka + przyciski + suwak
        ref_ctrl = ctk.CTkFrame(ref_body, fg_color="transparent")
        ref_ctrl.grid(row=0, column=1, sticky="ew")
        ref_ctrl.grid_columnconfigure(0, weight=1)

        self.ref_sciezka_var = ctk.StringVar(value="")
        self.ref_entry = ctk.CTkEntry(
            ref_ctrl, textvariable=self.ref_sciezka_var,
            placeholder_text="Ścieżka do obrazu referencyjnego...",
            state="disabled")
        self.ref_entry.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        ref_btns = ctk.CTkFrame(ref_ctrl, fg_color="transparent")
        ref_btns.grid(row=1, column=0, sticky="w", pady=(0, 8))

        self.ref_wybierz_btn = ctk.CTkButton(
            ref_btns, text="📂  Wybierz obraz...", width=150, height=30,
            state="disabled", command=self._wybierz_ref_obraz)
        self.ref_wybierz_btn.pack(side="left", padx=(0, 6))

        self.ref_usun_btn = ctk.CTkButton(
            ref_btns, text="Usuń", width=70, height=30,
            fg_color="#7f8c8d", hover_color="#626567",
            state="disabled", command=self._usun_ref_obraz)
        self.ref_usun_btn.pack(side="left")

        # Suwak siły stylu
        sila_row = ctk.CTkFrame(ref_ctrl, fg_color="transparent")
        sila_row.grid(row=2, column=0, sticky="ew")
        sila_row.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(sila_row, text="Siła stylu:", width=80, anchor="w"
                     ).grid(row=0, column=0)
        self.ref_sila_var = ctk.IntVar(value=60)
        self.ref_sila_slider = ctk.CTkSlider(
            sila_row, from_=10, to=100, variable=self.ref_sila_var,
            number_of_steps=18, state="disabled",
            command=self._ref_sila_zmiana)
        self.ref_sila_slider.grid(row=0, column=1, sticky="ew", padx=(6, 8))
        self.ref_sila_label = ctk.CTkLabel(sila_row, text="60%", width=38, anchor="w")
        self.ref_sila_label.grid(row=0, column=2)

        # ── Log ──
        log_frame = ctk.CTkFrame(lewa)
        log_frame.grid(row=4, column=0, sticky="nsew")
        log_frame.grid_rowconfigure(1, weight=1)
        log_frame.grid_columnconfigure(0, weight=1)

        log_header = ctk.CTkFrame(log_frame, fg_color="transparent")
        log_header.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        log_header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(log_header, text="Log",
                     font=ctk.CTkFont(size=14, weight="bold"), anchor="w"
                     ).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(log_header, text="Wyczysc log", width=90, height=26,
                      command=self._wyczysc_log).grid(row=0, column=1)

        self.log_text = ctk.CTkTextbox(
            log_frame, font=ctk.CTkFont(family="Consolas", size=12), state="disabled")
        self.log_text.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 10))

    def _build_prawa_kolumna(self):
        prawa = ctk.CTkScrollableFrame(self, corner_radius=0, fg_color="transparent")
        prawa.grid(row=0, column=1, sticky="nsew", padx=(6, 12), pady=12)
        prawa.grid_columnconfigure(0, weight=1)

        row = 0

        def sekcja(tekst, r):
            ctk.CTkLabel(prawa, text=tekst, font=ctk.CTkFont(size=14, weight="bold"),
                         anchor="w").grid(row=r, column=0, sticky="w", pady=(16, 4))

        def wiersz(rodzic, etykieta, widget_fn, r, **kw):
            ctk.CTkLabel(rodzic, text=etykieta, anchor="w", width=130
                         ).grid(row=r, column=0, sticky="w", padx=(12, 4), pady=5)
            w = widget_fn(rodzic, **kw)
            w.grid(row=r, column=1, sticky="ew", padx=(0, 12), pady=5)
            return w

        sekcja("Ustawienia", row); row += 1

        ustaw_frame = ctk.CTkFrame(prawa)
        ustaw_frame.grid(row=row, column=0, sticky="ew"); row += 1
        ustaw_frame.grid_columnconfigure(1, weight=1)

        self.typ_var = ctk.StringVar(value="Przeciwnik")
        wiersz(ustaw_frame, "Typ:", lambda p, **kw: ctk.CTkOptionMenu(
            p, variable=self.typ_var, values=list(PROMPT_TEMPLATES.keys()),
            command=self._zmiana_typu, **kw), 0)

        self.preset_var = ctk.StringVar(value="Dark Fantasy")
        wiersz(ustaw_frame, "Styl:", lambda p, **kw: ctk.CTkOptionMenu(
            p, variable=self.preset_var, values=list(STYLE_PRESETS.keys()),
            command=self._zmiana_preset, **kw), 1)

        self.rozmiar_var = ctk.StringVar(value="1024x1024")
        wiersz(ustaw_frame, "Rozmiar:", lambda p, **kw: ctk.CTkOptionMenu(
            p, variable=self.rozmiar_var,
            values=["1024x1024", "1024x1536", "1536x1024"], **kw), 2)

        self.jakosc_var = ctk.StringVar(value="medium")
        wiersz(ustaw_frame, "Jakość API:", lambda p, **kw: ctk.CTkOptionMenu(
            p, variable=self.jakosc_var, values=["low", "medium", "high"],
            command=lambda v: self._aktualizuj_koszt(), **kw), 3)

        # Jakość WebP
        ctk.CTkLabel(ustaw_frame, text="Jakość WebP:", anchor="w", width=130
                     ).grid(row=4, column=0, sticky="w", padx=(12, 4), pady=5)
        webp_row = ctk.CTkFrame(ustaw_frame, fg_color="transparent")
        webp_row.grid(row=4, column=1, sticky="ew", padx=(0, 12), pady=5)
        webp_row.grid_columnconfigure(0, weight=1)
        self.webp_var = ctk.IntVar(value=85)
        ctk.CTkSlider(webp_row, from_=50, to=100, variable=self.webp_var,
                      number_of_steps=50, command=self._webp_zmiana
                      ).grid(row=0, column=0, sticky="ew")
        self.webp_label = ctk.CTkLabel(webp_row, text="85", width=30, anchor="e")
        self.webp_label.grid(row=0, column=1, padx=(6, 0))

        # Opóźnienie
        ctk.CTkLabel(ustaw_frame, text="Opóźnienie (s):", anchor="w", width=130
                     ).grid(row=5, column=0, sticky="w", padx=(12, 4), pady=5)
        self.opoznienie_var = ctk.DoubleVar(value=1.5)
        ctk.CTkEntry(ustaw_frame, textvariable=self.opoznienie_var, width=80
                     ).grid(row=5, column=1, sticky="w", padx=(0, 12), pady=5)

        self.pomij_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(ustaw_frame, text="Pomiń istniejące pliki",
                        variable=self.pomij_var
                        ).grid(row=6, column=0, columnspan=2, sticky="w", padx=12, pady=8)

        # ── Folder wyjściowy ──
        sekcja("Folder wyjściowy", row); row += 1

        folder_frame = ctk.CTkFrame(prawa)
        folder_frame.grid(row=row, column=0, sticky="ew"); row += 1
        folder_frame.grid_columnconfigure(0, weight=1)

        self.folder_var = ctk.StringVar(value=str(Path.cwd() / "output"))
        ctk.CTkEntry(folder_frame, textvariable=self.folder_var
                     ).grid(row=0, column=0, sticky="ew", padx=(12, 6), pady=10)
        ctk.CTkButton(folder_frame, text="Wybierz...", width=90,
                      command=self._wybierz_folder
                      ).grid(row=0, column=1, padx=(0, 12), pady=10)

        # ── Koszt ──
        sekcja("Szacowany koszt", row); row += 1

        koszt_frame = ctk.CTkFrame(prawa)
        koszt_frame.grid(row=row, column=0, sticky="ew"); row += 1
        self.koszt_label = ctk.CTkLabel(koszt_frame,
            text="— pozycji  ×  $—  =  ~$—", font=ctk.CTkFont(size=13), anchor="w")
        self.koszt_label.grid(row=0, column=0, sticky="w", padx=12, pady=12)

        # ── Postęp ──
        sekcja("Postęp", row); row += 1

        prog_frame = ctk.CTkFrame(prawa)
        prog_frame.grid(row=row, column=0, sticky="ew"); row += 1
        prog_frame.grid_columnconfigure(0, weight=1)

        self.postep_bar = ctk.CTkProgressBar(prog_frame)
        self.postep_bar.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 4))
        self.postep_bar.set(0)
        self.postep_label = ctk.CTkLabel(prog_frame, text="Gotowy", anchor="w")
        self.postep_label.grid(row=1, column=0, sticky="w", padx=12, pady=(0, 12))

        # ── Przyciski ──
        sekcja("Akcje", row); row += 1

        btn_frame = ctk.CTkFrame(prawa, fg_color="transparent")
        btn_frame.grid(row=row, column=0, sticky="ew"); row += 1

        ctk.CTkButton(btn_frame, text="Suchy przebieg (bez kosztów)",
                      height=38, fg_color="#2e86c1", hover_color="#1a5276",
                      command=self._suchy_przebieg).pack(fill="x", pady=3)

        self.start_btn = ctk.CTkButton(
            btn_frame, text="▶  START — Generuj obrazy",
            height=48, font=ctk.CTkFont(size=15, weight="bold"),
            fg_color="#1e8449", hover_color="#145a32",
            command=self._start_generowanie)
        self.start_btn.pack(fill="x", pady=3)

        self.stop_btn = ctk.CTkButton(
            btn_frame, text="■  STOP",
            height=38, fg_color="#c0392b", hover_color="#922b21",
            state="disabled", command=self._stop_generowanie)
        self.stop_btn.pack(fill="x", pady=3)

        ctk.CTkButton(btn_frame, text="Otwórz folder wyjściowy",
                      height=36, fg_color="#7d3c98", hover_color="#6c3483",
                      command=self._otworz_folder).pack(fill="x", pady=3)

    # ── OBRAZ REFERENCYJNY ────────────────────────────────────────────────────

    def _przelacz_ref(self):
        aktywny = self.ref_aktywny_var.get()
        stan = "normal" if aktywny else "disabled"
        self.ref_wybierz_btn.configure(state=stan)
        self.ref_usun_btn.configure(state=stan)
        self.ref_sila_slider.configure(state=stan)
        self.ref_entry.configure(state=stan)
        self.ref_badge.configure(
            text="AKTYWNE" if aktywny else "WYŁĄCZONE",
            text_color="#2ecc71" if aktywny else "#7f8c8d"
        )

    def _wybierz_ref_obraz(self):
        sciezka = filedialog.askopenfilename(
            title="Wybierz obraz referencyjny",
            filetypes=[
                ("Obrazy", "*.png *.jpg *.jpeg *.webp *.bmp *.gif"),
                ("Wszystkie", "*.*")
            ]
        )
        if not sciezka:
            return
        self._ref_image_path = Path(sciezka)
        self.ref_sciezka_var.set(sciezka)
        self._aktualizuj_podglad_ref(sciezka)

    def _aktualizuj_podglad_ref(self, sciezka: str):
        try:
            img = Image.open(sciezka)
            self._ref_photo = ctk.CTkImage(light_image=img, dark_image=img, size=(86, 86))
            self.ref_podglad_label.configure(image=self._ref_photo, text="")
        except Exception:
            self.ref_podglad_label.configure(image=None, text="Błąd\nobrazu")

    def _usun_ref_obraz(self):
        self._ref_image_path = None
        self.ref_sciezka_var.set("")
        self._ref_photo = None
        self.ref_podglad_label.configure(image=None, text="Brak\nobrazu")

    def _ref_sila_zmiana(self, val):
        self.ref_sila_label.configure(text=f"{int(val)}%")

    # ── LOGIKA PROMPTU ────────────────────────────────────────────────────────

    def _sync_template_editor(self):
        if self.wlasny_prompt_var.get():
            return
        typ = self.typ_var.get()
        self.prompt_text.delete("0.0", "end")
        self.prompt_text.insert("0.0", PROMPT_TEMPLATES.get(typ, ""))

    def _zmiana_typu(self, val):
        self._sync_template_editor()
        self._aktualizuj_koszt()

    def _zmiana_preset(self, val):
        self._aktualizuj_koszt()

    def _przelacz_tryb_promptu(self):
        wlasny = self.wlasny_prompt_var.get()
        if wlasny:
            self.prompt_info.configure(
                text="Tryb własny: wpisz dowolny prompt. "
                     "{nazwa} = nazwa z listy,  {styl} = wybrany preset stylu.")
            self.zapisz_template_btn.configure(state="disabled")
            self.reset_template_btn.configure(state="disabled")
            self.prompt_text.delete("0.0", "end")
            self.prompt_text.insert("0.0",
                "{styl}, a character called '{nazwa}', full body, white background")
        else:
            self.prompt_info.configure(
                text="Edytujesz template dla wybranego typu. "
                     "{nazwa} = nazwa z listy,  {styl} = preset stylu.")
            self.zapisz_template_btn.configure(state="normal")
            self.reset_template_btn.configure(state="normal")
            self._sync_template_editor()

    def _zapisz_template(self):
        typ = self.typ_var.get()
        nowy = self.prompt_text.get("0.0", "end").strip()
        if not nowy:
            messagebox.showwarning("Pusty prompt", "Wpisz treść template.")
            return
        PROMPT_TEMPLATES[typ] = nowy
        self._log(f"Template '{typ}' zaktualizowany.", "zielony")

    def _reset_template(self):
        domyslne = {
            "Przeciwnik": (
                "{styl}, enemy creature called '{nazwa}', menacing and threatening, "
                "full body view, centered composition, suitable for enemy in RPG game"
            ),
            "Item": (
                "{styl}, game item '{nazwa}', iconic and clear, "
                "centered composition, suitable for inventory icon in RPG game"
            ),
            "Boss": (
                "{styl}, massive boss enemy called '{nazwa}', extremely detailed, "
                "imposing and powerful, full body view, centered composition, "
                "boss monster for RPG game"
            ),
            "NPC": (
                "{styl}, NPC character called '{nazwa}', friendly or neutral expression, "
                "full body view, centered composition, RPG game character"
            ),
        }
        typ = self.typ_var.get()
        PROMPT_TEMPLATES[typ] = domyslne.get(typ, "")
        self._sync_template_editor()
        self._log(f"Template '{typ}' zresetowany.", "zolty")

    # ── POZOSTAŁA LOGIKA ──────────────────────────────────────────────────────

    def _log(self, tekst: str, kolor: str = None):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", tekst + "\n")
        if kolor:
            start = self.log_text.index("end - 2 lines linestart")
            end = self.log_text.index("end - 1 chars")
            self.log_text.tag_add(kolor, start, end)
            self.log_text.tag_config("zielony", foreground="#2ecc71")
            self.log_text.tag_config("czerwony", foreground="#e74c3c")
            self.log_text.tag_config("zolty", foreground="#f39c12")
            self.log_text.tag_config("niebieski", foreground="#3498db")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _wyczysc_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("0.0", "end")
        self.log_text.configure(state="disabled")

    def _toggle_api_key(self):
        if self.api_entry.cget("show") == "*":
            self.api_entry.configure(show="")
            self.pokaz_key_btn.configure(text="Ukryj")
        else:
            self.api_entry.configure(show="*")
            self.pokaz_key_btn.configure(text="Pokaz")

    def _webp_zmiana(self, val):
        self.webp_label.configure(text=str(int(val)))

    def _wybierz_folder(self):
        folder = filedialog.askdirectory(title="Wybierz folder wyjściowy")
        if folder:
            self.folder_var.set(folder)

    def _otworz_folder(self):
        folder = Path(self.folder_var.get())
        folder.mkdir(parents=True, exist_ok=True)
        os.startfile(str(folder))

    def _wyczysc_liste(self):
        self.lista_text.delete("0.0", "end")
        self._aktualizuj_koszt()

    def _wczytaj_txt(self):
        sciezka = filedialog.askopenfilename(
            title="Wybierz plik TXT",
            filetypes=[("Pliki tekstowe", "*.txt"), ("Wszystkie", "*.*")]
        )
        if sciezka:
            with open(sciezka, encoding="utf-8") as f:
                self.lista_text.delete("0.0", "end")
                self.lista_text.insert("0.0", f.read())
            self._aktualizuj_koszt()

    def _wczytaj_json(self):
        sciezka = filedialog.askopenfilename(
            title="Wybierz plik JSON",
            filetypes=[("Pliki JSON", "*.json"), ("Wszystkie", "*.*")]
        )
        if not sciezka:
            return
        try:
            with open(sciezka, encoding="utf-8") as f:
                dane = json.load(f)
            linie = []
            for wpis in dane:
                if isinstance(wpis, str):
                    linie.append(wpis)
                elif isinstance(wpis, dict):
                    nazwa = wpis.get("nazwa", wpis.get("name", ""))
                    opis = wpis.get("opis", wpis.get("description", ""))
                    linie.append(f"{nazwa}  # {opis}" if opis else nazwa)
            self.lista_text.delete("0.0", "end")
            self.lista_text.insert("0.0", "\n".join(linie))
            self._aktualizuj_koszt()
        except Exception as e:
            messagebox.showerror("Błąd", f"Nie można wczytać JSON:\n{e}")

    def _pobierz_liste(self) -> list[dict]:
        wynik = []
        for linia in self.lista_text.get("0.0", "end").splitlines():
            linia = linia.strip()
            if not linia or linia.startswith("#"):
                continue
            if "  #" in linia:
                nazwa, opis = linia.split("  #", 1)
                wynik.append({"nazwa": nazwa.strip(), "opis": opis.strip()})
            else:
                wynik.append({"nazwa": linia, "opis": ""})
        return wynik

    def _aktualizuj_koszt(self, *_):
        n = len(self._pobierz_liste())
        k = KOSZT.get(self.jakosc_var.get(), 0.042)
        self.koszt_label.configure(
            text=f"{n} pozycji  ×  ${k:.3f}  =  ~${n * k:.2f} USD")

    def _zbuduj_prompt(self, nazwa: str, opis: str) -> str:
        preset = self.preset_var.get()
        styl_extra = self.styl_extra_var.get().strip()

        if preset == "Wlasny":
            styl = styl_extra
        else:
            styl = STYLE_PRESETS.get(preset, "")
            if styl_extra:
                styl = f"{styl}, {styl_extra}"

        # Jeśli obraz ref aktywny — dopisz info do promptu
        if self.ref_aktywny_var.get() and self._ref_image_path:
            sila = int(self.ref_sila_var.get())
            if sila >= 80:
                styl = f"{styl}, closely matching the style, colors and atmosphere of the reference image"
            elif sila >= 50:
                styl = f"{styl}, inspired by the style and color palette of the reference image"
            else:
                styl = f"{styl}, loosely inspired by the reference image style"

        szablon = self.prompt_text.get("0.0", "end").strip()
        if not szablon:
            typ = self.typ_var.get()
            szablon = PROMPT_TEMPLATES.get(typ, "{styl}, '{nazwa}'")

        prompt = szablon.format(styl=styl, nazwa=nazwa)
        if opis and "{opis}" not in szablon:
            prompt += f", {opis}"
        return prompt

    def _nazwa_do_pliku(self, nazwa: str) -> str:
        for z in ' /\\:*?"<>|':
            nazwa = nazwa.replace(z, "_")
        return nazwa.lower()

    # ── SUCHY PRZEBIEG ────────────────────────────────────────────────────────

    def _suchy_przebieg(self):
        lista = self._pobierz_liste()
        if not lista:
            messagebox.showwarning("Pusta lista", "Wpisz nazwy w polu listy.")
            return
        self._wyczysc_log()
        self._log("=== SUCHY PRZEBIEG — brak wysyłania requestów ===\n", "niebieski")

        tryb = "images.edit (z obrazem ref)" if (
            self.ref_aktywny_var.get() and self._ref_image_path) else "images.generate"
        self._log(f"Tryb API: {tryb}", "zolty")
        if self.ref_aktywny_var.get() and self._ref_image_path:
            self._log(f"Obraz ref: {self._ref_image_path}", "zolty")
            self._log(f"Siła stylu: {self.ref_sila_var.get()}%\n", "zolty")

        folder = Path(self.folder_var.get())
        for i, wpis in enumerate(lista, 1):
            prompt = self._zbuduj_prompt(wpis["nazwa"], wpis["opis"])
            plik = self._nazwa_do_pliku(wpis["nazwa"]) + ".webp"
            self._log(f"[{i:3}/{len(lista)}] {wpis['nazwa']}")
            self._log(f"         Plik:   {folder / plik}")
            self._log(f"         Prompt: {prompt[:120]}...")

        n = len(lista)
        k = KOSZT.get(self.jakosc_var.get(), 0.042)
        self._log(f"\nEstymowany koszt: {n} × ${k:.3f} = ~${n * k:.2f} USD", "zolty")

    # ── GENEROWANIE ───────────────────────────────────────────────────────────

    def _start_generowanie(self):
        api_key = self.api_key_var.get().strip()
        if not api_key:
            messagebox.showerror("Brak klucza API", "Wpisz klucz OpenAI API.")
            return
        lista = self._pobierz_liste()
        if not lista:
            messagebox.showwarning("Pusta lista", "Wpisz nazwy w polu listy.")
            return
        if self.ref_aktywny_var.get() and not self._ref_image_path:
            messagebox.showwarning("Brak obrazu", "Zaznaczono obraz referencyjny, ale nie wybrano pliku.")
            return

        self.generowanie_aktywne = True
        self._stop_flag = False
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.postep_bar.set(0)
        self.postep_label.configure(text="Trwa generowanie...")
        self._wyczysc_log()

        threading.Thread(
            target=self._generuj_wszystko, args=(api_key, lista), daemon=True
        ).start()

    def _stop_generowanie(self):
        self._stop_flag = True
        self._log("Zatrzymywanie po bieżącym obrazie...", "zolty")

    def _generuj_obraz(self, client: OpenAI, prompt: str) -> bytes:
        """Generuje obraz — z obrazem referencyjnym lub bez."""
        rozmiar = self.rozmiar_var.get()
        jakosc = self.jakosc_var.get()
        uzyj_ref = self.ref_aktywny_var.get() and self._ref_image_path

        if uzyj_ref:
            # Konwertuj do PNG w tymczasowym pliku — OpenAI SDK wymaga prawdziwego file object
            tmp_path = Path(self._ref_image_path).parent / "_ref_tmp.png"
            img_ref = Image.open(self._ref_image_path).convert("RGBA")
            img_ref.save(tmp_path, format="PNG")

            with open(tmp_path, "rb") as f:
                response = client.images.edit(
                    model="gpt-image-1",
                    image=f,
                    prompt=prompt,
                    size=rozmiar,
                    quality=jakosc,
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
                size=rozmiar,
                quality=jakosc,
                n=1,
            )

        b64 = response.data[0].b64_json
        return base64.b64decode(b64)

    def _generuj_wszystko(self, api_key: str, lista: list[dict]):
        client = OpenAI(api_key=api_key)
        folder = Path(self.folder_var.get())
        folder.mkdir(parents=True, exist_ok=True)
        webp_jakosc = int(self.webp_var.get())
        opoznienie = float(self.opoznienie_var.get())
        pomij = self.pomij_var.get()
        uzyj_ref = self.ref_aktywny_var.get() and self._ref_image_path

        sukces = bledy = pominiete = 0
        n = len(lista)

        self._log(f"Folder: {folder}", "niebieski")
        tryb = f"z obrazem ref ({self._ref_image_path.name}, {self.ref_sila_var.get()}%)" if uzyj_ref else "bez ref"
        self._log(f"Generowanie {n} obrazów — {tryb}\n")

        for i, wpis in enumerate(lista, 1):
            if self._stop_flag:
                self._log("Zatrzymano przez użytkownika.", "zolty")
                break

            nazwa = wpis["nazwa"]
            plik_nazwa = self._nazwa_do_pliku(nazwa) + ".webp"
            sciezka = folder / plik_nazwa

            self.after(0, lambda p=i/n, l=f"[{i}/{n}] {nazwa}": self._set_postep(p, l))

            if pomij and sciezka.exists() and sciezka.stat().st_size > 1024:
                self._log(f"[{i:3}/{n}] {nazwa}  →  POMINIETO ({sciezka.stat().st_size // 1024} KB)", "zolty")
                pominiete += 1
                continue

            prompt = self._zbuduj_prompt(nazwa, wpis["opis"])
            self._log(f"[{i:3}/{n}] {nazwa}  →  generowanie...")

            try:
                dane_png = self._generuj_obraz(client, prompt)
                img = Image.open(io.BytesIO(dane_png))
                img.save(sciezka, "WEBP", quality=webp_jakosc, method=6)
                kb = sciezka.stat().st_size // 1024
                self._log(f"[{i:3}/{n}] {nazwa}  →  OK  ({kb} KB)", "zielony")
                sukces += 1
            except Exception as e:
                import traceback
                self._log(f"[{i:3}/{n}] {nazwa}  →  BŁĄD: {e}", "czerwony")
                self._log(f"         Szczegóły: {traceback.format_exc().splitlines()[-2]}", "czerwony")
                bledy += 1

            if i < n and not self._stop_flag:
                time.sleep(opoznienie)

        self._log(
            f"\n{'='*40}\nGotowe!\n"
            f"  Wygenerowano: {sukces}\n"
            f"  Pominieto:    {pominiete}\n"
            f"  Błędy:        {bledy}\n",
            "niebieski" if bledy == 0 else "zolty"
        )
        self.after(0, self._koniec_generowania, sukces, bledy)

    def _set_postep(self, wartosc: float, tekst: str):
        self.postep_bar.set(wartosc)
        self.postep_label.configure(text=tekst)

    def _koniec_generowania(self, sukces: int, bledy: int):
        self.generowanie_aktywne = False
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.postep_bar.set(1.0)
        self.postep_label.configure(
            text=f"Gotowe! Wygenerowano: {sukces}" + (f"  |  Błędy: {bledy}" if bledy else ""))
        if bledy == 0 and sukces > 0:
            messagebox.showinfo("Gotowe!", f"Wygenerowano {sukces} obrazów.")


# ─── URUCHOMIENIE ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = GeneratorApp()
    app.mainloop()
