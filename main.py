import os
import shutil
import zipfile
import threading
import queue
import time
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
import patoolib

# Set theme and appearance
ctk.set_appearance_mode("dark")  # Modes: "System", "Dark", "Light"
ctk.set_default_color_theme("blue")  # Themes: "blue", "green", "dark-blue"

class FolderExtractorApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Configure window
        self.title("Multi-Folder Extractor & Harvester")
        self.geometry("1100x750")
        self.minsize(950, 650)

        # Threading state variables
        self.processing_queue = queue.Queue()
        self.is_processing = False
        self.stop_requested = False
        self.selected_source_folders = []
        self.target_dir = ""

        # Setup GUI Grid Layout (2 columns: left for settings, right for logs/status)
        self.grid_columnconfigure(0, weight=1, minsize=420)
        self.grid_columnconfigure(1, weight=2, minsize=500)
        self.grid_rowconfigure(0, weight=1)

        self.create_left_panel()
        self.create_right_panel()

        # Start periodic GUI updates from queue
        self.after(100, self.poll_queue)

    def create_left_panel(self):
        # Left Panel Frame
        left_frame = ctk.CTkFrame(self, corner_radius=15, fg_color="transparent")
        left_frame.grid(row=0, column=0, sticky="nsew", padx=15, pady=15)
        left_frame.grid_columnconfigure(0, weight=1)
        left_frame.grid_rowconfigure(5, weight=1) # The folders listbox row will expand

        # Title
        title_label = ctk.CTkLabel(
            left_frame, 
            text="📁 Extractor & Harvester", 
            font=ctk.CTkFont(size=22, weight="bold")
        )
        title_label.grid(row=0, column=0, sticky="w", padx=10, pady=(10, 20))

        # --- STEP 1: Source Selection ---
        source_group = ctk.CTkFrame(left_frame, corner_radius=10)
        source_group.grid(row=1, column=0, sticky="ew", padx=10, pady=10)
        source_group.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            source_group, 
            text="1. Select Source Folders", 
            font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=15, pady=(10, 5))

        btn_scan_parent = ctk.CTkButton(
            source_group,
            text="🔍 Scan Parent Folder",
            fg_color="#1f538d",
            hover_color="#14375e",
            command=self.select_and_scan_parent
        )
        btn_scan_parent.grid(row=1, column=0, padx=15, pady=10, sticky="ew")

        btn_add_individual = ctk.CTkButton(
            source_group,
            text="➕ Add Folder(s) Manually",
            fg_color="#2b2b2b",
            hover_color="#3b3b3b",
            command=self.add_individual_folders
        )
        btn_add_individual.grid(row=1, column=1, padx=15, pady=10, sticky="ew")

        # --- STEP 2: Selected Folders List ---
        list_label_frame = ctk.CTkFrame(left_frame, fg_color="transparent")
        list_label_frame.grid(row=2, column=0, sticky="ew", padx=10, pady=(15, 2))
        list_label_frame.grid_columnconfigure(0, weight=1)

        self.folders_count_lbl = ctk.CTkLabel(
            list_label_frame, 
            text="Selected Folders: 0", 
            font=ctk.CTkFont(size=12, weight="bold")
        )
        self.folders_count_lbl.grid(row=0, column=0, sticky="w", padx=5)

        btn_clear_folders = ctk.CTkButton(
            list_label_frame,
            text="Clear List",
            width=80,
            height=20,
            fg_color="#9c2a2a",
            hover_color="#731d1d",
            font=ctk.CTkFont(size=11),
            command=self.clear_folders_list
        )
        btn_clear_folders.grid(row=0, column=1, sticky="e", padx=5)

        # Folder List Box (using a Scrollable Frame)
        self.folders_list_frame = ctk.CTkScrollableFrame(
            left_frame, 
            height=180, 
            label_text="Directories to process"
        )
        self.folders_list_frame.grid(row=3, column=0, sticky="nsew", padx=10, pady=5)
        self.folder_checkboxes = {}

        # --- STEP 3: Target Folder Selection ---
        target_group = ctk.CTkFrame(left_frame, corner_radius=10)
        target_group.grid(row=4, column=0, sticky="ew", padx=10, pady=10)
        target_group.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            target_group, 
            text="2. Select Destination Folder", 
            font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=15, pady=(10, 5))

        self.target_path_lbl = ctk.CTkLabel(
            target_group, 
            text="No destination selected...", 
            text_color="gray", 
            anchor="w",
            wraplength=350,
            justify="left"
        )
        self.target_path_lbl.grid(row=1, column=0, columnspan=2, sticky="ew", padx=15, pady=5)

        btn_select_target = ctk.CTkButton(
            target_group,
            text="📁 Choose Destination Folder",
            fg_color="#2b5e3b",
            hover_color="#1d3f28",
            command=self.select_target_folder
        )
        btn_select_target.grid(row=2, column=0, columnspan=2, padx=15, pady=(5, 15), sticky="ew")

        # --- STEP 4: Settings & Options ---
        settings_group = ctk.CTkFrame(left_frame, corner_radius=10)
        settings_group.grid(row=5, column=0, sticky="nsew", padx=10, pady=10)
        settings_group.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            settings_group, 
            text="⚙️ Options", 
            font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=15, pady=(10, 5))

        # Operation Type (Copy vs Move)
        ctk.CTkLabel(settings_group, text="Operation Mode:").grid(row=1, column=0, sticky="w", padx=15, pady=5)
        self.op_mode_var = ctk.StringVar(value="Copy")
        self.op_mode_menu = ctk.CTkOptionMenu(
            settings_group, 
            values=["Copy Files", "Move Files"], 
            variable=self.op_mode_var
        )
        self.op_mode_menu.grid(row=1, column=1, sticky="ew", padx=15, pady=5)

        # Archive Extraction Toggle
        self.extract_archives_var = ctk.BooleanVar(value=True)
        self.extract_chk = ctk.CTkCheckBox(
            settings_group, 
            text="Extract archives (ZIP, RAR, etc.)", 
            variable=self.extract_archives_var,
            onvalue=True,
            offvalue=False
        )
        self.extract_chk.grid(row=2, column=0, columnspan=2, sticky="w", padx=15, pady=5)

        # Regular Files Toggle
        self.copy_regular_var = ctk.BooleanVar(value=True)
        self.copy_regular_chk = ctk.CTkCheckBox(
            settings_group,
            text="Collect regular files (All formats)",
            variable=self.copy_regular_var,
            onvalue=True,
            offvalue=False
        )
        self.copy_regular_chk.grid(row=3, column=0, columnspan=2, sticky="w", padx=15, pady=5)

        # Duplicate Handling
        ctk.CTkLabel(settings_group, text="Duplicate Names:").grid(row=4, column=0, sticky="w", padx=15, pady=5)
        self.dup_resolve_var = ctk.StringVar(value="Auto-Rename")
        self.dup_resolve_menu = ctk.CTkOptionMenu(
            settings_group, 
            values=["Auto-Rename", "Overwrite", "Skip"], 
            variable=self.dup_resolve_var
        )
        self.dup_resolve_menu.grid(row=4, column=1, sticky="ew", padx=15, pady=5)

        # Recurse subfolders
        self.recurse_subfolders_var = ctk.BooleanVar(value=True)
        self.recurse_chk = ctk.CTkCheckBox(
            settings_group,
            text="Scan folders recursively (Include sub-subfolders)",
            variable=self.recurse_subfolders_var,
            onvalue=True,
            offvalue=False
        )
        self.recurse_chk.grid(row=5, column=0, columnspan=2, sticky="w", padx=15, pady=(5, 15))

    def create_right_panel(self):
        # Right Panel Frame
        right_frame = ctk.CTkFrame(self, corner_radius=15, fg_color="transparent")
        right_frame.grid(row=0, column=1, sticky="nsew", padx=15, pady=15)
        right_frame.grid_columnconfigure(0, weight=1)
        right_frame.grid_rowconfigure(2, weight=1) # Log area expands

        # --- STATS PANEL ---
        stats_frame = ctk.CTkFrame(right_frame, corner_radius=10)
        stats_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=10)
        stats_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)

        # Status displays
        self.stat_folders = self.create_stat_widget(stats_frame, "📁 Folders Done", "0 / 0", 0, 0)
        self.stat_files = self.create_stat_widget(stats_frame, "📄 Files Done", "0", 0, 1)
        self.stat_skipped = self.create_stat_widget(stats_frame, "⚠️ Skipped", "0", 0, 2)
        self.stat_errors = self.create_stat_widget(stats_frame, "❌ Errors", "0", 0, 3)

        # --- PROGRESS BAR ---
        progress_frame = ctk.CTkFrame(right_frame, fg_color="transparent")
        progress_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=5)
        progress_frame.grid_columnconfigure(0, weight=1)

        self.progress_bar = ctk.CTkProgressBar(progress_frame)
        self.progress_bar.set(0)
        self.progress_bar.grid(row=0, column=0, sticky="ew", padx=5, pady=5)

        self.progress_lbl = ctk.CTkLabel(progress_frame, text="Ready to scan or extract", font=ctk.CTkFont(size=12))
        self.progress_lbl.grid(row=1, column=0, sticky="w", padx=5)

        # --- REAL-TIME LOG WINDOW ---
        log_frame = ctk.CTkFrame(right_frame, corner_radius=10)
        log_frame.grid(row=2, column=0, sticky="nsew", padx=10, pady=10)
        log_frame.grid_columnconfigure(0, weight=1)
        log_frame.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            log_frame, 
            text="📝 Activity Log", 
            font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=0, column=0, sticky="w", padx=15, pady=(10, 5))

        self.log_txt = ctk.CTkTextbox(log_frame, font=ctk.CTkFont(family="Consolas", size=11))
        self.log_txt.grid(row=1, column=0, sticky="nsew", padx=15, pady=(5, 15))
        self.log_txt.configure(state="disabled")

        # --- CONTROL BUTTONS ---
        controls_frame = ctk.CTkFrame(right_frame, fg_color="transparent")
        controls_frame.grid(row=3, column=0, sticky="ew", padx=10, pady=10)
        controls_frame.grid_columnconfigure((0, 1, 2), weight=1)

        self.btn_start = ctk.CTkButton(
            controls_frame,
            text="🚀 Start Extraction",
            height=45,
            fg_color="#1d733e",
            hover_color="#14522c",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.start_processing
        )
        self.btn_start.grid(row=0, column=0, padx=5, pady=5, sticky="ew")

        self.btn_stop = ctk.CTkButton(
            controls_frame,
            text="🛑 Abort",
            height=45,
            fg_color="#a83232",
            hover_color="#7d2424",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.request_stop,
            state="disabled"
        )
        self.btn_stop.grid(row=0, column=1, padx=5, pady=5, sticky="ew")

        self.btn_open_dest = ctk.CTkButton(
            controls_frame,
            text="📂 Open Destination",
            height=45,
            fg_color="#2b2b2b",
            hover_color="#3b3b3b",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.open_destination_folder
        )
        self.btn_open_dest.grid(row=0, column=2, padx=5, pady=5, sticky="ew")

    def create_stat_widget(self, parent, label, init_val, row, col):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=row, column=col, padx=10, pady=15, sticky="nsew")
        
        lbl_name = ctk.CTkLabel(frame, text=label, font=ctk.CTkFont(size=11, weight="bold"), text_color="gray")
        lbl_name.pack(anchor="center")
        
        lbl_val = ctk.CTkLabel(frame, text=init_val, font=ctk.CTkFont(size=18, weight="bold"))
        lbl_val.pack(anchor="center")
        return lbl_val

    # --- ACTION HANDLERS ---

    def log(self, message, category="INFO"):
        prefix = f"[{category}] "
        timestamp = time.strftime("%H:%M:%S ")
        full_msg = f"{timestamp}{prefix}{message}\n"
        self.processing_queue.put(("LOG", full_msg))

    def select_and_scan_parent(self):
        parent = filedialog.askdirectory(title="Select Parent Directory Containing Subfolders")
        if not parent:
            return
        
        self.log(f"Scanning parent directory: {parent}", "SCAN")
        # Run scan in a background thread to prevent UI freezing
        threading.Thread(target=self._scan_parent_thread, args=(parent,), daemon=True).start()

    def _scan_parent_thread(self, parent):
        try:
            subdirs = []
            for item in os.listdir(parent):
                full_path = os.path.join(parent, item)
                if os.path.isdir(full_path):
                    subdirs.append(full_path)
            
            subdirs.sort()
            
            if not subdirs:
                self.processing_queue.put(("ALERT", f"No subfolders found inside: {parent}"))
                self.log(f"No subfolders found in {parent}", "WARNING")
                return

            self.processing_queue.put(("ADD_FOLDERS", subdirs))
            self.log(f"Found {len(subdirs)} subfolders in {parent}", "SUCCESS")
        except Exception as e:
            self.log(f"Error scanning parent directory: {e}", "ERROR")
            self.processing_queue.put(("ALERT", f"Failed to scan folder:\n{e}"))

    def add_individual_folders(self):
        # Allow multi folder selection logic
        # Tkinter askdirectory does not support selecting multiple folders in one dialog.
        # But we can allow selecting one folder at a time, and append it.
        folder = filedialog.askdirectory(title="Add Folder to Extract From")
        if folder:
            self.add_folders_to_list([folder])
            self.log(f"Added source folder: {folder}", "INFO")

    def add_folders_to_list(self, folder_paths):
        for path in folder_paths:
            if path not in self.selected_source_folders:
                self.selected_source_folders.append(path)
                
                # Create a checkbox row in our scrollable frame
                cb_var = ctk.BooleanVar(value=True)
                cb = ctk.CTkCheckBox(
                    self.folders_list_frame, 
                    text=os.path.basename(path),
                    variable=cb_var,
                    font=ctk.CTkFont(size=11)
                )
                cb.pack(fill="x", padx=10, pady=2, anchor="w")
                
                # Bind hover event manually to show full path if needed
                self.folder_checkboxes[path] = (cb, cb_var)
        
        self.update_folders_lbl()

    def clear_folders_list(self):
        for cb, _ in self.folder_checkboxes.values():
            cb.destroy()
        self.folder_checkboxes.clear()
        self.selected_source_folders.clear()
        self.update_folders_lbl()
        self.log("Source folders list cleared", "INFO")

    def update_folders_lbl(self):
        count = len(self.selected_source_folders)
        self.folders_count_lbl.configure(text=f"Selected Folders: {count}")

    def select_target_folder(self):
        target = filedialog.askdirectory(title="Select Destination Directory")
        if target:
            self.target_dir = target
            self.target_path_lbl.configure(text=target, text_color="white")
            self.log(f"Set target directory to: {target}", "INFO")

    def open_destination_folder(self):
        if self.target_dir and os.path.exists(self.target_dir):
            os.startfile(self.target_dir)
        else:
            messagebox.showwarning("Warning", "Destination directory does not exist or has not been set.")

    def request_stop(self):
        if self.is_processing:
            self.stop_requested = True
            self.btn_stop.configure(state="disabled", text="Stopping...")
            self.log("Stop requested. Waiting for current file process to complete...", "WARNING")

    # --- BACKGROUND PROCESSING LOGIC ---

    def start_processing(self):
        if self.is_processing:
            return

        # Validate inputs
        active_folders = [path for path, (cb, var) in self.folder_checkboxes.items() if var.get()]
        if not active_folders:
            messagebox.showerror("Error", "Please add and select at least one source folder to extract from.")
            return

        if not self.target_dir or not os.path.exists(self.target_dir):
            messagebox.showerror("Error", "Please select a valid destination folder.")
            return

        # Ensure at least one extraction mode is active
        if not self.extract_archives_var.get() and not self.copy_regular_var.get():
            messagebox.showerror("Error", "Please select at least one operation: 'Extract archives' or 'Collect regular files'.")
            return

        # Reset Stats
        self.stat_folders.configure(text=f"0 / {len(active_folders)}")
        self.stat_files.configure(text="0")
        self.stat_skipped.configure(text="0")
        self.stat_errors.configure(text="0")
        self.progress_bar.set(0)
        self.progress_lbl.configure(text="Starting extraction process...")
        self.clear_log()

        # Update controls state
        self.is_processing = True
        self.stop_requested = False
        self.btn_start.configure(state="disabled")
        self.btn_stop.configure(state="normal", text="🛑 Abort")
        self.op_mode_menu.configure(state="disabled")
        self.dup_resolve_menu.configure(state="disabled")
        self.extract_chk.configure(state="disabled")
        self.copy_regular_chk.configure(state="disabled")
        self.recurse_chk.configure(state="disabled")

        # Start processing thread
        thread = threading.Thread(
            target=self.processing_thread_worker, 
            args=(active_folders,), 
            daemon=True
        )
        thread.start()

    def processing_thread_worker(self, folders):
        total_folders = len(folders)
        files_processed = 0
        skipped_count = 0
        error_count = 0

        self.log(f"Starting operation on {total_folders} folders.", "START")
        self.log(f"Destination folder: {self.target_dir}", "START")
        self.log(f"Mode: {self.op_mode_var.get()} | Duplicate Strategy: {self.dup_resolve_var.get()}", "START")
        self.log(f"Archive Extract: {self.extract_archives_var.get()} | Regular Files: {self.copy_regular_var.get()}", "START")

        archive_extensions = {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"}

        for idx, folder in enumerate(folders):
            if self.stop_requested:
                self.log("Operation aborted by user.", "ABORT")
                break

            self.log(f"Processing folder [{idx+1}/{total_folders}]: {os.path.basename(folder)}", "FOLDER")
            self.processing_queue.put(("UPDATE_STATUS", f"Processing: {os.path.basename(folder)}"))

            # Scan the folder for files
            files_to_process = []
            try:
                if self.recurse_subfolders_var.get():
                    for root_dir, _, files in os.walk(folder):
                        for file in files:
                            files_to_process.append(os.path.join(root_dir, file))
                else:
                    for item in os.listdir(folder):
                        full_path = os.path.join(folder, item)
                        if os.path.isfile(full_path):
                            files_to_process.append(full_path)
            except Exception as e:
                self.log(f"Failed to scan folder {folder}: {e}", "ERROR")
                error_count += 1
                self.processing_queue.put(("UPDATE_STATS", (f"{idx+1} / {total_folders}", files_processed, skipped_count, error_count)))
                continue

            # Process each file
            for file_path in files_to_process:
                if self.stop_requested:
                    break

                try:
                    filename = os.path.basename(file_path)
                    _, ext = os.path.splitext(filename.lower())

                    # Check if file is an archive
                    is_archive = ext in archive_extensions

                    # Option 1: File is archive and extraction is enabled
                    if is_archive and self.extract_archives_var.get():
                        self.log(f"Extracting archive: {filename}", "ARCHIVE")
                        # Perform extraction
                        try:
                            # patool is robust for multiple formats including zip/rar/7z
                            patoolib.extract_archive(file_path, outdir=self.target_dir, verbosity=-1)
                            self.log(f"Successfully extracted: {filename}", "SUCCESS")
                            files_processed += 1
                        except Exception as archive_err:
                            # Fallback to python standard zipfile for zip files if patool has issues
                            if ext == ".zip":
                                try:
                                    with zipfile.ZipFile(file_path, 'r') as zip_ref:
                                        zip_ref.extractall(self.target_dir)
                                    self.log(f"Extracted zip via fallback: {filename}", "SUCCESS")
                                    files_processed += 1
                                    continue
                                except Exception as fallback_err:
                                    pass
                            
                            self.log(f"Failed to extract {filename}: {archive_err}", "ERROR")
                            error_count += 1

                    # Option 2: Copy/Move files
                    elif self.copy_regular_var.get():
                        # Determine unique filename if conflicts exist
                        target_path = os.path.join(self.target_dir, filename)
                        action = "copied" if self.op_mode_var.get() == "Copy Files" else "moved"

                        if os.path.exists(target_path):
                            dup_strategy = self.dup_resolve_var.get()
                            if dup_strategy == "Skip":
                                self.log(f"Skipped duplicate: {filename}", "SKIP")
                                skipped_count += 1
                                continue
                            elif dup_strategy == "Auto-Rename":
                                new_name = self.get_unique_filename(self.target_dir, filename)
                                target_path = os.path.join(self.target_dir, new_name)
                                self.log(f"Renamed duplicate {filename} -> {new_name}", "RENAME")
                            # "Overwrite" logic will simply overwrite because target_path is unchanged

                        # Execute File operation
                        if self.op_mode_var.get() == "Copy Files":
                            shutil.copy2(file_path, target_path)
                        else:
                            shutil.move(file_path, target_path)

                        self.log(f"File {action}: {filename}", "SUCCESS")
                        files_processed += 1

                except Exception as file_err:
                    self.log(f"Error processing {os.path.basename(file_path)}: {file_err}", "ERROR")
                    error_count += 1

                # Update status and stats
                self.processing_queue.put(("UPDATE_STATS", (f"{idx+1} / {total_folders}", files_processed, skipped_count, error_count)))
                self.processing_queue.put(("UPDATE_PROGRESS", (idx + 1) / total_folders))

            # Update final folder completion stats
            self.processing_queue.put(("UPDATE_STATS", (f"{idx+1} / {total_folders}", files_processed, skipped_count, error_count)))
            self.processing_queue.put(("UPDATE_PROGRESS", (idx + 1) / total_folders))

        # Finalize
        self.processing_queue.put(("FINISHED", (total_folders, files_processed, skipped_count, error_count)))

    def get_unique_filename(self, dest_dir, filename):
        name, ext = os.path.splitext(filename)
        counter = 1
        new_name = filename
        while os.path.exists(os.path.join(dest_dir, new_name)):
            new_name = f"{name}_{counter}{ext}"
            counter += 1
        return new_name

    # --- QUEUE POLLING & GUI UPDATING ---

    def poll_queue(self):
        while not self.processing_queue.empty():
            try:
                task = self.processing_queue.get_nowait()
                task_type = task[0]

                if task_type == "LOG":
                    self.append_log(task[1])

                elif task_type == "ADD_FOLDERS":
                    self.add_folders_to_list(task[1])

                elif task_type == "ALERT":
                    messagebox.showinfo("Message", task[1])

                elif task_type == "UPDATE_STATUS":
                    self.progress_lbl.configure(text=task[1])

                elif task_type == "UPDATE_PROGRESS":
                    self.progress_bar.set(task[1])

                elif task_type == "UPDATE_STATS":
                    folders, files, skipped, errors = task[1]
                    self.stat_folders.configure(text=folders)
                    self.stat_files.configure(text=str(files))
                    self.stat_skipped.configure(text=str(skipped))
                    self.stat_errors.configure(text=str(errors))

                elif task_type == "FINISHED":
                    total, files, skipped, errors = task[1]
                    self.is_processing = False
                    self.progress_bar.set(1.0)
                    self.progress_lbl.configure(text="Operation completed!")
                    
                    # Re-enable controls
                    self.btn_start.configure(state="normal")
                    self.btn_stop.configure(state="disabled")
                    self.op_mode_menu.configure(state="normal")
                    self.dup_resolve_menu.configure(state="normal")
                    self.extract_chk.configure(state="normal")
                    self.copy_regular_chk.configure(state="normal")
                    self.recurse_chk.configure(state="normal")

                    status_msg = f"Done! Processed {files} files.\nSkipped: {skipped} | Errors: {errors}"
                    if self.stop_requested:
                        status_msg = "Process aborted!\n" + status_msg
                    messagebox.showinfo("Extraction Summary", status_msg)
                    self.log(status_msg, "FINISHED")

            except queue.Empty:
                break
        
        # Schedule next poll
        self.after(100, self.poll_queue)

    def append_log(self, text):
        self.log_txt.configure(state="normal")
        self.log_txt.insert("end", text)
        self.log_txt.see("end")
        self.log_txt.configure(state="disabled")

    def clear_log(self):
        self.log_txt.configure(state="normal")
        self.log_txt.delete("0.0", "end")
        self.log_txt.configure(state="disabled")

if __name__ == "__main__":
    app = FolderExtractorApp()
    app.mainloop()
