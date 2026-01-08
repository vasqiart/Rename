#!/usr/bin/env python3
"""
Rename - macOS Desktop App
Renames multiple PDF files in the same folder using a base name and sequential numbering.
"""

import tkinter as tk
from tkinter import ttk, filedialog
from pathlib import Path
import os
import tempfile
import re

# Try to import tkinterdnd2 for drag & drop support
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_AVAILABLE = True
except (ImportError, ModuleNotFoundError):
    DND_AVAILABLE = False
    TkinterDnD = None
    DND_FILES = None


class RenameApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Rename")
        self.root.geometry("600x800")
        self.root.resizable(False, False)
        # Set light background
        self.root.configure(bg='#F5F5F7')
        
        # Configure style for Apple-like minimal design
        self.style = ttk.Style()
        self.style.theme_use('clam')
        self.configure_styles()
        
        # State
        self.selected_files = []  # List of Path objects
        self.base_name = tk.StringVar()
        self.undo_mapping = {}  # {new_path: original_path} for undo
        self.last_rename_success = False
        
        # Build UI
        self.build_ui()
        
        # Bind drag and drop
        self.setup_drag_drop()
        
        # Show DnD status if unavailable
        if not DND_AVAILABLE:
            self.dnd_status_label.config(
                text="Drag & drop disabled. Install dependencies: python3 -m pip install -r requirements.txt"
            )
        
    def configure_styles(self):
        """Configure ttk styles for Apple-like minimal design."""
        # Title style - dark gray
        self.style.configure('Title.TLabel', 
                           font=('SF Pro Display', 16, 'normal'),
                           foreground='#1D1D1F',
                           background='#F5F5F7')
        
        # Body text - slightly muted
        self.style.configure('Body.TLabel', 
                           font=('SF Pro Display', 11, 'normal'),
                           foreground='#6E6E73',
                           background='#F5F5F7')
        
        # Section label - medium gray
        self.style.configure('Section.TLabel',
                           font=('SF Pro Display', 11, 'normal'),
                           foreground='#424245',
                           background='#FFFFFF')
        
        # Primary button - Apple blue
        self.style.configure('Primary.TButton',
                           font=('SF Pro Display', 11, 'normal'),
                           background='#007AFF',
                           foreground='white',
                           borderwidth=0,
                           focuscolor='none',
                           padding=(20, 8))
        self.style.map('Primary.TButton',
                      background=[('active', '#0051D5'), ('disabled', '#C7C7CC')])
        
        # Secondary button - light gray
        self.style.configure('Secondary.TButton',
                           font=('SF Pro Display', 11, 'normal'),
                           background='#F2F2F7',
                           foreground='#1D1D1F',
                           borderwidth=1,
                           relief=tk.FLAT,
                           focuscolor='none',
                           padding=(20, 8))
        self.style.map('Secondary.TButton',
                      background=[('active', '#E5E5EA'), ('disabled', '#F2F2F7')],
                      foreground=[('disabled', '#C7C7CC')])
        
        # Entry style
        self.style.configure('Entry.TEntry',
                           font=('SF Pro Display', 11, 'normal'),
                           fieldbackground='white',
                           borderwidth=0,
                           relief=tk.FLAT,
                           padding=8)
        
        # Button style (default)
        self.style.configure('Button.TButton', font=('SF Pro Display', 11, 'normal'))
        
    def build_ui(self):
        """Build the user interface."""
        # Main container with padding and light background
        main_frame = tk.Frame(self.root, bg='#F5F5F7')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Configure grid weights for main_frame
        main_frame.grid_rowconfigure(5, weight=1)  # Preview card row expands
        main_frame.grid_columnconfigure(0, weight=1)
        
        # Row 0: Drag & drop area card
        drop_card = tk.Frame(
            main_frame,
            bg='white',
            relief=tk.FLAT,
            borderwidth=1,
            highlightbackground='#E5E5EA',
            highlightthickness=1
        )
        drop_card.grid(row=0, column=0, sticky='ew', pady=(0, 15))
        
        self.drop_frame = tk.Frame(
            drop_card,
            bg='white',
            height=100
        )
        self.drop_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        self.drop_frame.pack_propagate(False)
        
        self.drop_label = tk.Label(
            self.drop_frame,
            text="Drag & drop PDF files here",
            font=('SF Pro Display', 11),
            fg='#6E6E73',
            bg='white',
            cursor='hand2'
        )
        self.drop_label.pack(expand=True)
        
        # Store drop_card for hover effects and default styles
        self.drop_card = drop_card
        self.drop_card_original_bg = '#E5E5EA'
        self.drop_card_original_thickness = 1
        self.drop_frame_original_bg = 'white'
        
        # Row 1: Select Files button
        select_btn = ttk.Button(
            main_frame,
            text="Select Files",
            command=self.select_files,
            style='Secondary.TButton'
        )
        select_btn.grid(row=1, column=0, pady=(0, 20))
        
        # Row 2: Files list card
        files_card = tk.Frame(
            main_frame,
            bg='white',
            relief=tk.FLAT,
            borderwidth=1,
            highlightbackground='#E5E5EA',
            highlightthickness=1
        )
        files_card.grid(row=2, column=0, sticky='ew', pady=(0, 15))
        
        files_frame = tk.Frame(files_card, bg='white')
        files_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)
        
        files_label = tk.Label(
            files_frame,
            text="Files",
            font=('SF Pro Display', 11),
            fg='#424245',
            bg='white',
            anchor=tk.W
        )
        files_label.pack(fill=tk.X, pady=(0, 8))
        
        # File list with scrollbar
        file_listbox_frame = tk.Frame(files_frame, bg='white')
        file_listbox_frame.pack(fill=tk.BOTH, expand=True)
        
        file_scrollbar = ttk.Scrollbar(file_listbox_frame)
        file_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.file_listbox = tk.Listbox(
            file_listbox_frame,
            font=('SF Pro Display', 10),
            yscrollcommand=file_scrollbar.set,
            selectmode=tk.SINGLE,
            height=3,
            bg='white',
            fg='#1D1D1F',
            selectbackground='#E5E5EA',
            selectforeground='#1D1D1F',
            borderwidth=0,
            highlightthickness=0,
            relief=tk.FLAT
        )
        self.file_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        file_scrollbar.config(command=self.file_listbox.yview)
        
        # Row 3: Base name input
        name_frame = tk.Frame(main_frame, bg='#F5F5F7')
        name_frame.grid(row=3, column=0, sticky='ew', pady=(0, 15))
        
        name_label = tk.Label(
            name_frame,
            text="Base Name",
            font=('SF Pro Display', 11),
            fg='#424245',
            bg='#F5F5F7',
            anchor=tk.W
        )
        name_label.pack(fill=tk.X, pady=(0, 8))
        
        # Entry with focus-indicating frame
        self.entry_frame = tk.Frame(
            name_frame,
            bg='#E5E5EA',
            relief=tk.FLAT,
            borderwidth=1
        )
        self.entry_frame.pack(fill=tk.X)
        
        self.name_entry = tk.Entry(
            self.entry_frame,
            textvariable=self.base_name,
            font=('SF Pro Display', 11),
            bd=0,
            highlightthickness=0,
            insertbackground='#1D1D1F',  # Caret color (dark, visible on white)
            insertwidth=2,  # Cursor width
            bg='white',
            fg='#1D1D1F'
        )
        self.name_entry.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)
        
        self.name_entry.bind('<KeyRelease>', self.on_base_name_change)
        # Focus indication
        self.name_entry.bind('<FocusIn>', self.on_entry_focus_in)
        self.name_entry.bind('<FocusOut>', self.on_entry_focus_out)
        # Prevent auto-selection on click
        self.name_entry.bind('<Button-1>', self.on_entry_click)
        
        # Row 4: DnD status label (shown if DnD is unavailable)
        self.dnd_status_label = tk.Label(
            main_frame,
            text="",
            font=('SF Pro Display', 10),
            fg='#6E6E73',
            bg='#F5F5F7'
        )
        self.dnd_status_label.grid(row=4, column=0, pady=(0, 5))
        
        # Row 5: Preview list card (expands)
        preview_card = tk.Frame(
            main_frame,
            bg='white',
            relief=tk.FLAT,
            borderwidth=1,
            highlightbackground='#E5E5EA',
            highlightthickness=1
        )
        preview_card.grid(row=5, column=0, sticky='nsew', pady=(0, 15))
        
        preview_frame = tk.Frame(preview_card, bg='white')
        preview_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)
        
        preview_label = tk.Label(
            preview_frame,
            text="Preview",
            font=('SF Pro Display', 11),
            fg='#424245',
            bg='white',
            anchor=tk.W
        )
        preview_label.pack(fill=tk.X, pady=(0, 8))
        
        # Listbox with scrollbar
        listbox_frame = tk.Frame(preview_frame, bg='white')
        listbox_frame.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(listbox_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.preview_listbox = tk.Listbox(
            listbox_frame,
            font=('SF Pro Display', 10),
            yscrollcommand=scrollbar.set,
            selectmode=tk.SINGLE,
            bg='white',
            fg='#1D1D1F',
            selectbackground='#E5E5EA',
            selectforeground='#1D1D1F',
            borderwidth=0,
            highlightthickness=0,
            relief=tk.FLAT
        )
        self.preview_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.preview_listbox.yview)
        
        # Row 6: Error message label
        self.error_label = tk.Label(
            main_frame,
            text="",
            font=('SF Pro Display', 11),
            fg='#D70015',
            bg='#F5F5F7'
        )
        self.error_label.grid(row=6, column=0, pady=(0, 10))
        
        # Row 7: Progress bar
        self.progress = ttk.Progressbar(
            main_frame,
            mode='indeterminate',
            length=300
        )
        self.progress.grid(row=7, column=0, pady=(0, 15))
        self.progress.grid_remove()  # Hidden by default
        
        # Row 8: Buttons frame (always visible at bottom)
        buttons_frame = tk.Frame(main_frame, bg='#F5F5F7')
        buttons_frame.grid(row=8, column=0, sticky='ew')
        
        self.rename_btn = ttk.Button(
            buttons_frame,
            text="Rename",
            command=self.rename_files,
            style='Primary.TButton'
        )
        self.rename_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        self.undo_btn = ttk.Button(
            buttons_frame,
            text="Undo",
            command=self.undo_rename,
            style='Secondary.TButton',
            state=tk.DISABLED
        )
        self.undo_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        self.reset_btn = ttk.Button(
            buttons_frame,
            text="Reset",
            command=self.reset_ui,
            style='Secondary.TButton'
        )
        self.reset_btn.pack(side=tk.LEFT)
        
    def on_drop_enter(self, event=None):
        """Handle drop enter event - visual feedback."""
        self.drop_card.config(highlightbackground='#007AFF', highlightthickness=2)
        self.drop_frame.config(bg='#F0F8FF')  # Light blue background
        self.drop_label.config(bg='#F0F8FF')
    
    def on_drop_leave(self, event=None):
        """Handle drop leave event - revert visual feedback."""
        self.drop_card.config(
            highlightbackground=self.drop_card_original_bg,
            highlightthickness=self.drop_card_original_thickness
        )
        self.drop_frame.config(bg=self.drop_frame_original_bg)
        self.drop_label.config(bg=self.drop_frame_original_bg)
    
    def setup_drag_drop(self):
        """Setup drag and drop functionality."""
        # Make drop frame clickable to open file picker
        self.drop_frame.bind('<Button-1>', lambda e: self.select_files())
        self.drop_label.bind('<Button-1>', lambda e: self.select_files())
        
        # Hover effects for drop area (mouse hover, not drag)
        def on_enter(e):
            self.drop_card.config(highlightbackground='#007AFF')
        
        def on_leave(e):
            self.drop_card.config(highlightbackground=self.drop_card_original_bg)
        
        self.drop_frame.bind('<Enter>', on_enter)
        self.drop_frame.bind('<Leave>', on_leave)
        self.drop_label.bind('<Enter>', on_enter)
        self.drop_label.bind('<Leave>', on_leave)
        self.drop_card.bind('<Enter>', on_enter)
        self.drop_card.bind('<Leave>', on_leave)
        
        # Setup tkinterdnd2 drag and drop if available
        if DND_AVAILABLE:
            try:
                # Register drop target on drop_frame (the main drop area)
                self.drop_frame.drop_target_register(DND_FILES)
                self.drop_frame.dnd_bind('<<DropEnter>>', self.on_drop_enter)
                self.drop_frame.dnd_bind('<<DropLeave>>', self.on_drop_leave)
                self.drop_frame.dnd_bind('<<Drop>>', self.on_drop)
                
                # Also register on drop_label (child widget - macOS often drops here)
                self.drop_label.drop_target_register(DND_FILES)
                self.drop_label.dnd_bind('<<DropEnter>>', self.on_drop_enter)
                self.drop_label.dnd_bind('<<DropLeave>>', self.on_drop_leave)
                self.drop_label.dnd_bind('<<Drop>>', self.on_drop)
                
                # Also register on card for larger drop area
                self.drop_card.drop_target_register(DND_FILES)
                self.drop_card.dnd_bind('<<DropEnter>>', self.on_drop_enter)
                self.drop_card.dnd_bind('<<DropLeave>>', self.on_drop_leave)
                self.drop_card.dnd_bind('<<Drop>>', self.on_drop)
            except Exception as e:
                print(f"Warning: Could not setup drag & drop: {e}")
    
    def parse_dropped_files(self, data):
        """Parse event.data from tkinterdnd2 into a list of file paths.
        Handles macOS Finder drops with curly braces, spaces, and special characters.
        tkinterdnd2 returns paths in format: "{/path1} {/path2}" or "/path1 /path2"
        """
        files = []
        if not data:
            return files
        
        try:
            # Use tk's splitlist method which handles the format properly
            # This works for both single and multiple files
            file_strings = self.root.tk.splitlist(data)
            
            for file_str in file_strings:
                # Clean up the string - remove any remaining braces or quotes
                file_str = file_str.strip('{}').strip('"').strip("'").strip()
                
                if not file_str:
                    continue
                
                try:
                    path = Path(file_str)
                    # Verify the path exists and is a file
                    if path.exists() and path.is_file():
                        files.append(path)
                except (ValueError, OSError):
                    # Skip invalid paths
                    continue
                    
        except Exception:
            # Fallback: try manual parsing if splitlist fails
            # Remove outer braces
            data = data.strip()
            if data.startswith('{') and data.endswith('}'):
                data = data[1:-1]
            
            # Split by '} {' pattern
            parts = data.split('} {')
            
            for part in parts:
                part = part.strip('{}').strip('"').strip("'").strip()
                if not part:
                    continue
                try:
                    path = Path(part)
                    if path.exists() and path.is_file():
                        files.append(path)
                except (ValueError, OSError):
                    continue
        
        return files
    
    def on_drop(self, event):
        """Handle file drop event."""
        if not DND_AVAILABLE:
            return
        
        try:
            # Reset visual feedback
            self.on_drop_leave()
            
            # Parse dropped file paths
            all_files = self.parse_dropped_files(event.data)
            
            if not all_files:
                self.show_error("No valid files were dropped.")
                return
            
            # Separate PDFs and non-PDFs
            pdf_files = []
            non_pdf_files = []
            
            for file_path in all_files:
                if file_path.suffix.lower() == '.pdf':
                    pdf_files.append(file_path)
                else:
                    non_pdf_files.append(file_path)
            
            # If any non-PDF files were dropped, show error
            if non_pdf_files:
                non_pdf_names = [f.name for f in non_pdf_files[:3]]  # Show first 3
                if len(non_pdf_files) > 3:
                    non_pdf_names.append(f"... and {len(non_pdf_files) - 3} more")
                self.show_error(f"Only PDF files are allowed. Rejected: {', '.join(non_pdf_names)}")
                # Still process PDFs if any were dropped
                if not pdf_files:
                    return
            
            # If we have PDFs, add them
            if pdf_files:
                self.add_files(pdf_files)
            else:
                self.show_error("Please drop PDF files only.")
                
        except Exception as e:
            self.show_error(f"Error processing dropped files: {str(e)}")
            self.on_drop_leave()
    
    def on_entry_focus_in(self, event=None):
        """Handle entry focus in event."""
        # Change frame border color to indicate focus
        self.entry_frame.config(bg='#007AFF', borderwidth=2)
        
        # Prevent auto-selection to ensure caret (|) is always visible
        # Use after(0) to clear selection after OS/IME processing
        self.root.after(0, lambda: self.name_entry.selection_clear())
        # Do NOT move caret position - respect user's click position
    
    def on_entry_click(self, event=None):
        """Handle entry click event - clear selection after click."""
        # Clear selection after click (after OS processes the click)
        # This prevents blue background selection from appearing
        self.root.after(0, lambda: self.name_entry.selection_clear())
    
    def on_entry_focus_out(self, event=None):
        """Handle entry focus out event."""
        # Return frame to normal style
        self.entry_frame.config(bg='#E5E5EA', borderwidth=1)
        
    def select_files(self):
        """Open file picker to select PDF files."""
        files = filedialog.askopenfilenames(
            title="Select PDF Files",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")]
        )
        
        if files:
            pdf_files = [Path(f) for f in files if Path(f).suffix.lower() == '.pdf']
            if pdf_files:
                self.add_files(pdf_files)
            else:
                self.show_error("Please select PDF files only.")
    
    def add_files(self, files):
        """Add files to the selection."""
        if not files:
            return
        
        # Check all are PDFs
        non_pdf = [f for f in files if f.suffix.lower() != '.pdf']
        if non_pdf:
            self.show_error("Only PDF files are allowed.")
            return
        
        # If there are already selected files, check that new files are in the same folder
        if self.selected_files:
            existing_folder = self.selected_files[0].parent
            # Check all incoming files are in the same folder as existing selection
            mismatched = [f for f in files if f.parent != existing_folder]
            if mismatched:
                self.show_error("All files must be in the same folder.")
                return
        else:
            # If no existing selection, check all incoming files are in the same folder
            folders = {f.parent for f in files}
            if len(folders) > 1:
                self.show_error("All files must be in the same folder.")
                return
        
        # Append files that are not already in selection (avoid duplicates)
        existing_paths = set(self.selected_files)
        new_files = [f for f in files if f not in existing_paths]
        self.selected_files.extend(new_files)
        
        self.clear_error()
        self.update_file_list()
        self.update_preview()
    
    def sanitize_base_name(self, name):
        """Replace invalid macOS filename characters with underscore."""
        # Invalid characters: / : * ? " < > |
        invalid_chars = r'[/:*?"<>|]'
        return re.sub(invalid_chars, '_', name)
    
    def on_base_name_change(self, event=None):
        """Update preview when base name changes."""
        # Clear selection after input (prevents blue background from IME or other sources)
        self.root.after(0, lambda: self.name_entry.selection_clear())
        self.update_preview()
    
    def update_file_list(self):
        """Update the file list showing selected files."""
        self.file_listbox.delete(0, tk.END)
        
        for file_path in self.selected_files:
            self.file_listbox.insert(tk.END, file_path.name)
    
    def update_preview(self):
        """Update the preview listbox to show only new filenames."""
        self.preview_listbox.delete(0, tk.END)
        
        if not self.selected_files:
            return
        
        base_name = self.base_name.get().strip()
        if not base_name:
            return
        
        sanitized_base = self.sanitize_base_name(base_name)
        
        # Show only the new filenames (future names)
        for idx in range(1, len(self.selected_files) + 1):
            new_name = f"{sanitized_base}_{idx:03d}.pdf"
            self.preview_listbox.insert(tk.END, new_name)
    
    def show_error(self, message):
        """Display an error message."""
        self.error_label.config(text=message)
    
    def clear_error(self):
        """Clear error message."""
        self.error_label.config(text="")
    
    def validate_before_rename(self):
        """Perform pre-checks before renaming."""
        # Check base name
        base_name = self.base_name.get().strip()
        if not base_name:
            self.show_error("Base name is required.")
            return False
        
        # Check files selected
        if not self.selected_files:
            self.show_error("Please select at least one PDF file.")
            return False
        
        # Check all are PDFs
        non_pdf = [f for f in self.selected_files if f.suffix.lower() != '.pdf']
        if non_pdf:
            self.show_error("Only PDF files are allowed.")
            return False
        
        # Check all in same folder
        folders = {f.parent for f in self.selected_files}
        if len(folders) > 1:
            self.show_error("All files must be in the same folder.")
            return False
        
        # Check for existing target filenames
        sanitized_base = self.sanitize_base_name(base_name)
        folder = self.selected_files[0].parent
        
        for idx, file_path in enumerate(self.selected_files, start=1):
            new_name = f"{sanitized_base}_{idx:03d}.pdf"
            target_path = folder / new_name
            
            # Skip if it's the same file
            if target_path == file_path:
                continue
            
            # Check if target exists
            if target_path.exists():
                self.show_error(f"Target filename already exists: {new_name}")
                return False
        
        return True
    
    def rename_files(self):
        """Rename files using safe two-step process."""
        if not self.validate_before_rename():
            return
        
        base_name = self.base_name.get().strip()
        sanitized_base = self.sanitize_base_name(base_name)
        folder = self.selected_files[0].parent
        
        # Store mapping for undo: {new_path: original_path}
        undo_mapping = {}
        # Store (original_path, temp_path) pairs in order
        temp_pairs = []
        
        try:
            # Show progress
            self.progress.grid()
            self.progress.start()
            self.rename_btn.config(state=tk.DISABLED)
            self.clear_error()
            self.root.update()
            
            # Step 1: Rename to temporary unique filenames
            for file_path in self.selected_files:
                # Create unique temporary filename
                temp_fd, temp_path = tempfile.mkstemp(
                    suffix='.pdf',
                    dir=str(folder),
                    prefix='.rename_temp_'
                )
                os.close(temp_fd)
                temp_path = Path(temp_path)
                
                # Rename to temp
                file_path.rename(temp_path)
                temp_pairs.append((file_path, temp_path))
            
            # Step 2: Rename temp files to final names (preserving order)
            for idx, (original_path, temp_path) in enumerate(temp_pairs, start=1):
                new_name = f"{sanitized_base}_{idx:03d}.pdf"
                final_path = folder / new_name
                
                # Rename temp to final
                temp_path.rename(final_path)
                undo_mapping[final_path] = original_path
            
            # Store undo mapping
            self.undo_mapping = undo_mapping
            self.last_rename_success = True
            self.undo_btn.config(state=tk.NORMAL)
            
            # Update selected files list to reflect new paths
            self.selected_files = [folder / f"{sanitized_base}_{idx:03d}.pdf" 
                                 for idx in range(1, len(self.selected_files) + 1)]
            
            self.update_file_list()
            self.update_preview()
            self.clear_error()
            
        except Exception as e:
            # Restore files from temp if something went wrong
            for original_path, temp_path in temp_pairs:
                if temp_path.exists():
                    try:
                        temp_path.rename(original_path)
                    except:
                        pass
            
            self.show_error(f"Error during rename: {str(e)}")
            self.last_rename_success = False
            
        finally:
            # Clean up any remaining temp files
            for _, temp_path in temp_pairs:
                if temp_path.exists():
                    try:
                        temp_path.unlink()
                    except:
                        pass
            
            self.progress.stop()
            self.progress.grid_remove()
            self.rename_btn.config(state=tk.NORMAL)
            self.root.update()
    
    def undo_rename(self):
        """Undo the last rename operation."""
        if not self.undo_mapping:
            return
        
        try:
            self.progress.grid()
            self.progress.start()
            self.undo_btn.config(state=tk.DISABLED)
            self.clear_error()
            self.root.update()
            
            # Restore original filenames
            for new_path, original_path in self.undo_mapping.items():
                if new_path.exists():
                    new_path.rename(original_path)
            
            # Update selected files to original paths
            self.selected_files = list(self.undo_mapping.values())
            
            # Clear undo mapping
            self.undo_mapping = {}
            self.last_rename_success = False
            self.undo_btn.config(state=tk.DISABLED)
            
            self.update_file_list()
            self.update_preview()
            self.clear_error()
            
        except Exception as e:
            self.show_error(f"Error during undo: {str(e)}")
            
        finally:
            self.progress.stop()
            self.progress.grid_remove()
            # Set Undo button state based on whether undo_mapping exists
            if self.undo_mapping:
                self.undo_btn.config(state=tk.NORMAL)
            else:
                self.undo_btn.config(state=tk.DISABLED)
            self.root.update()
    
    def reset_ui(self):
        """Reset UI state (does not touch files on disk)."""
        self.selected_files = []
        self.base_name.set("")
        self.undo_mapping = {}
        self.last_rename_success = False
        self.file_listbox.delete(0, tk.END)
        self.preview_listbox.delete(0, tk.END)
        self.clear_error()
        self.undo_btn.config(state=tk.DISABLED)
        self.progress.stop()
        self.progress.grid_remove()


def main():
    # Use TkinterDnD if available, otherwise fall back to regular Tk
    # Only check for ImportError/ModuleNotFoundError - don't catch other exceptions
    if DND_AVAILABLE and TkinterDnD is not None:
        # tkinterdnd2 is available, use TkinterDnD root
        root = TkinterDnD.Tk()
    else:
        # tkinterdnd2 is not available, use regular Tk
        # Status message will be shown in the app window
        root = tk.Tk()
    
    app = RenameApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
