# XIV Mentor Roulette Tracker
from collections import Counter
from datetime import date
import tkinter as tk
from tkinter import messagebox, ttk

from db import get_connection, load_duty_data, save_duty_data
from models import Duty, Roulette


class XIVRouletteTracker:
    """Object-oriented Tkinter GUI with a Tracker view and a Dashboard view."""

    def __init__(self, root: tk.Tk) -> None:
        """Initialize application state, build pages, and bind events."""
        self.root = root
        self.root.title("FFXIV Mentor Roulette Tracker")
        self.root.geometry("1080x660")
        self.root.minsize(900, 560)

        # Load persisted Duty objects (each containing its Roulette history)
        self.duty_list: list[Duty] = load_duty_data()
        # Tracks the currently selected Duty object in `self.duty_list`
        self.selected_duty: Duty | None = None

        # Cached roulette breakdown tuples `(label, count, share_pct)` for chart redraws
        self._expansion_chart_data: list[tuple[str, int, float]] = []
        self._type_chart_data: list[tuple[str, int, float]] = []

        self._configure_styles()
        self._build_layout()
        self._bind_events()
        self._refresh_duty_tree()
        self._refresh_dashboard()

        # Intercept window close ("X") so unsaved changes are handled gracefully
        self.root.protocol("WM_DELETE_WINDOW", self._on_close_window)

    def _configure_styles(self) -> None:
        """Apply a clean `ttk` theme and consistent widget padding."""
        style = ttk.Style(self.root)
        available_themes = style.theme_names()
        if "clam" in available_themes:
            style.theme_use("clam")

        style.configure("Header.TLabel", font=("Segoe UI", 12, "bold"))
        style.configure("Subheader.TLabel", font=("Segoe UI", 10, "bold"))
        style.configure("KPIValue.TLabel", font=("Segoe UI", 18, "bold"))
        style.configure("KPILabel.TLabel", font=("Segoe UI", 9))
        style.configure("Action.TButton", padding=(10, 5))
        style.configure("Nav.TButton", padding=(12, 5))
        style.configure("SaveExit.TButton", font=("Segoe UI", 10, "bold"), padding=(14, 7))

    def _build_layout(self) -> None:
        """Construct top page navigation, stacked pages, and bottom Save & Exit bar."""
        # Top-level container uses grid geometry management so rows/columns resize evenly
        main_container = ttk.Frame(self.root, padding=12)
        main_container.grid(row=0, column=0, sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        main_container.columnconfigure(0, weight=1)
        main_container.rowconfigure(1, weight=1)

        self._build_nav_bar(main_container)

        # Stacked page container: both pages occupy row=1, col=0; `tkraise()` swaps views
        pages_container = ttk.Frame(main_container)
        pages_container.grid(row=1, column=0, pady=(8, 10), sticky="nsew")
        pages_container.columnconfigure(0, weight=1)
        pages_container.rowconfigure(0, weight=1)

        self.tracker_page = ttk.Frame(pages_container)
        self.dashboard_page = ttk.Frame(pages_container)

        for page in (self.tracker_page, self.dashboard_page):
            page.grid(row=0, column=0, sticky="nsew")
            page.columnconfigure(0, weight=1)
            page.rowconfigure(0, weight=1)

        self._build_tracker_page(self.tracker_page)
        self._build_dashboard_page(self.dashboard_page)
        self._build_bottom_bar(main_container)

        # Start on the Tracker page
        self.show_page("tracker")

    def _build_nav_bar(self, parent: ttk.Frame) -> None:
        """Build the top bar allowing switching between Tracker and Dashboard pages."""
        nav_frame = ttk.Frame(parent)
        nav_frame.grid(row=0, column=0, sticky="ew")
        nav_frame.columnconfigure(2, weight=1)

        self.tracker_nav_btn = ttk.Button(
            nav_frame,
            text="Duty Tracker",
            style="Nav.TButton",
            command=lambda: self.show_page("tracker"),
        )
        self.dashboard_nav_btn = ttk.Button(
            nav_frame,
            text="Dashboard",
            style="Nav.TButton",
            command=lambda: self.show_page("dashboard"),
        )

        self.tracker_nav_btn.grid(row=0, column=0, padx=(0, 6))
        self.dashboard_nav_btn.grid(row=0, column=1)

        self.active_page_label = ttk.Label(
            nav_frame, text="View: Duty Tracker", style="Subheader.TLabel"
        )
        self.active_page_label.grid(row=0, column=2, sticky="e")

    def show_page(self, page_name: str) -> None:
        """Bring the requested page to the front and refresh dashboard metrics/charts."""
        if page_name == "dashboard":
            self._refresh_dashboard()
            self.dashboard_page.tkraise()
            self.active_page_label.configure(text="View: Analytics Dashboard")
        else:
            self.tracker_page.tkraise()
            self.active_page_label.configure(text="View: Duty Tracker")

    def _build_tracker_page(self, container: ttk.Frame) -> None:
        """Build the two-column Tracker page inside `container`."""
        container.columnconfigure(0, weight=1, minsize=430)
        container.columnconfigure(1, weight=1, minsize=410)
        container.rowconfigure(0, weight=1)

        self._build_left_column(container)
        self._build_right_column(container)

    def _build_left_column(self, parent: ttk.Frame) -> None:
        """Build the left pane containing a scrollable `ttk.Treeview` of duties."""
        left_frame = ttk.Labelframe(parent, text="Duties & Roulette Summary", padding=10)
        left_frame.grid(row=0, column=0, padx=(0, 8), sticky="nsew")
        left_frame.columnconfigure(0, weight=1)
        left_frame.rowconfigure(1, weight=1)

        # Quick filter input to narrow down duties by title, type, or expansion
        filter_bar = ttk.Frame(left_frame)
        filter_bar.grid(row=0, column=0, columnspan=2, pady=(0, 8), sticky="ew")
        filter_bar.columnconfigure(1, weight=1)

        ttk.Label(filter_bar, text="Filter:").grid(row=0, column=0, padx=(0, 6), sticky="w")
        self.filter_var = tk.StringVar()
        self.filter_entry = ttk.Entry(filter_bar, textvariable=self.filter_var)
        self.filter_entry.grid(row=0, column=1, sticky="ew")

        columns = ("title", "duty_type", "expansion", "roulettes")
        self.duty_tree = ttk.Treeview(
            left_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        self.duty_tree.heading("title", text="Duty Title")
        self.duty_tree.heading("duty_type", text="Type")
        self.duty_tree.heading("expansion", text="Expansion")
        self.duty_tree.heading("roulettes", text="Logs")

        self.duty_tree.column("title", width=180, anchor="w")
        self.duty_tree.column("duty_type", width=85, anchor="w")
        self.duty_tree.column("expansion", width=95, anchor="w")
        self.duty_tree.column("roulettes", width=55, anchor="center")

        # Attach vertical and horizontal scrollbars to the Treeview
        y_scroll = ttk.Scrollbar(left_frame, orient="vertical", command=self.duty_tree.yview)
        x_scroll = ttk.Scrollbar(left_frame, orient="horizontal", command=self.duty_tree.xview)
        self.duty_tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.duty_tree.grid(row=1, column=0, sticky="nsew")
        y_scroll.grid(row=1, column=1, sticky="ns")
        x_scroll.grid(row=2, column=0, sticky="ew")

    def _build_right_column(self, parent: ttk.Frame) -> None:
        """Build the right pane with duty form fields, CRUD buttons, and roulette logger."""
        right_frame = ttk.Frame(parent)
        right_frame.grid(row=0, column=1, padx=(8, 0), sticky="nsew")
        right_frame.columnconfigure(0, weight=1)
        right_frame.rowconfigure(1, weight=1)

        # --- Section 1: Duty Details Form ---
        form_frame = ttk.Labelframe(right_frame, text="Duty Details", padding=10)
        form_frame.grid(row=0, column=0, sticky="ew")
        form_frame.columnconfigure(1, weight=1)

        ttk.Label(form_frame, text="Title:").grid(row=0, column=0, padx=(0, 8), pady=4, sticky="w")
        self.title_var = tk.StringVar()
        self.title_entry = ttk.Entry(form_frame, textvariable=self.title_var)
        self.title_entry.grid(row=0, column=1, pady=4, sticky="ew")

        ttk.Label(form_frame, text="Duty Type:").grid(row=1, column=0, padx=(0, 8), pady=4, sticky="w")
        self.duty_type_var = tk.StringVar()
        self.duty_type_entry = ttk.Entry(form_frame, textvariable=self.duty_type_var)
        self.duty_type_entry.grid(row=1, column=1, pady=4, sticky="ew")

        ttk.Label(form_frame, text="Expansion:").grid(row=2, column=0, padx=(0, 8), pady=4, sticky="w")
        self.expansion_var = tk.StringVar()
        self.expansion_entry = ttk.Entry(form_frame, textvariable=self.expansion_var)
        self.expansion_entry.grid(row=2, column=1, pady=4, sticky="ew")

        # Duty CRUD buttons: Add, Update, Delete, Clear Form
        btn_frame = ttk.Frame(form_frame)
        btn_frame.grid(row=3, column=0, columnspan=2, pady=(10, 2), sticky="ew")
        for col in range(4):
            btn_frame.columnconfigure(col, weight=1)

        self.add_btn = ttk.Button(
            btn_frame, text="Add", style="Action.TButton", command=self.add_duty
        )
        self.update_btn = ttk.Button(
            btn_frame, text="Update", style="Action.TButton", command=self.update_duty
        )
        self.delete_btn = ttk.Button(
            btn_frame, text="Delete", style="Action.TButton", command=self.delete_duty
        )
        self.clear_btn = ttk.Button(
            btn_frame, text="Clear Form", style="Action.TButton", command=self.clear_form
        )

        self.add_btn.grid(row=0, column=0, padx=2, sticky="ew")
        self.update_btn.grid(row=0, column=1, padx=2, sticky="ew")
        self.delete_btn.grid(row=0, column=2, padx=2, sticky="ew")
        self.clear_btn.grid(row=0, column=3, padx=2, sticky="ew")

        # --- Section 2: Roulette Logging & History for Selected Duty ---
        roulette_frame = ttk.Labelframe(
            right_frame, text="Roulette Records for Selected Duty", padding=10
        )
        roulette_frame.grid(row=1, column=0, pady=(10, 0), sticky="nsew")
        roulette_frame.columnconfigure(1, weight=1)
        roulette_frame.rowconfigure(4, weight=1)

        ttk.Label(roulette_frame, text="Date (YYYY-MM-DD):").grid(
            row=0, column=0, padx=(0, 8), pady=3, sticky="w"
        )
        self.roulette_date_var = tk.StringVar(value=date.today().isoformat())
        self.roulette_date_entry = ttk.Entry(roulette_frame, textvariable=self.roulette_date_var)
        self.roulette_date_entry.grid(row=0, column=1, pady=3, sticky="ew")

        self.completed_var = tk.BooleanVar(value=True)
        self.completed_check = ttk.Checkbutton(
            roulette_frame, text="Duty Completed", variable=self.completed_var
        )
        self.completed_check.grid(row=1, column=0, columnspan=2, pady=3, sticky="w")

        ttk.Label(roulette_frame, text="Notes:").grid(
            row=2, column=0, padx=(0, 8), pady=3, sticky="w"
        )
        self.notes_var = tk.StringVar()
        self.notes_entry = ttk.Entry(roulette_frame, textvariable=self.notes_var)
        self.notes_entry.grid(row=2, column=1, pady=3, sticky="ew")

        self.log_roulette_btn = ttk.Button(
            roulette_frame,
            text="Log Roulette",
            style="Action.TButton",
            command=self.log_roulette,
        )
        self.log_roulette_btn.grid(row=3, column=0, columnspan=2, pady=(6, 8), sticky="ew")

        # Read-only log viewer showing roulettes belonging to the selected duty
        self.log_text = tk.Text(roulette_frame, height=8, wrap="word", state="disabled")
        log_scroll = ttk.Scrollbar(roulette_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)

        self.log_text.grid(row=4, column=0, sticky="nsew")
        log_scroll.grid(row=4, column=1, sticky="ns")

    def _build_dashboard_page(self, container: ttk.Frame) -> None:
        """Build the Dashboard page with roulette completion rate and bar charts."""
        container.columnconfigure(0, weight=1)
        container.columnconfigure(1, weight=1)
        container.rowconfigure(0, weight=0)
        container.rowconfigure(1, weight=1)

        # --- Top Row: Logged Roulette Completion Rate ---
        completion_frame = ttk.Labelframe(
            container, text="Logged Roulette Completion Rate", padding=12
        )
        completion_frame.grid(row=0, column=0, columnspan=2, pady=(0, 10), sticky="ew")
        for col in range(3):
            completion_frame.columnconfigure(col, weight=1)

        self.completion_rate_var = tk.StringVar(value="0.0%")
        self.completed_count_var = tk.StringVar(value="0 / 0 roulettes completed")
        self.total_roulettes_var = tk.StringVar(value="0 logged roulettes")

        kpi1 = ttk.Frame(completion_frame)
        kpi1.grid(row=0, column=0, sticky="w")
        ttk.Label(
            kpi1, text="Percentage of Roulettes Completed", style="KPILabel.TLabel"
        ).pack(anchor="w")
        ttk.Label(kpi1, textvariable=self.completion_rate_var, style="KPIValue.TLabel").pack(
            anchor="w"
        )

        kpi2 = ttk.Frame(completion_frame)
        kpi2.grid(row=0, column=1, sticky="w")
        ttk.Label(kpi2, text="Completed vs. Logged", style="KPILabel.TLabel").pack(anchor="w")
        ttk.Label(kpi2, textvariable=self.completed_count_var, style="Subheader.TLabel").pack(
            anchor="w", pady=(6, 0)
        )

        kpi3 = ttk.Frame(completion_frame)
        kpi3.grid(row=0, column=2, sticky="e")
        ttk.Label(kpi3, text="Total Roulette Logs", style="KPILabel.TLabel").pack(anchor="w")
        ttk.Label(kpi3, textvariable=self.total_roulettes_var, style="Subheader.TLabel").pack(
            anchor="w", pady=(6, 0)
        )

        self.completion_bar = ttk.Progressbar(
            completion_frame, orient="horizontal", mode="determinate", maximum=100
        )
        self.completion_bar.grid(row=1, column=0, columnspan=3, pady=(10, 0), sticky="ew")

        # --- Bottom Left: Bar Chart of Logged Roulettes by Expansion ---
        expansion_frame = ttk.Labelframe(
            container, text="Logged Roulettes by Expansion", padding=10
        )
        expansion_frame.grid(row=1, column=0, padx=(0, 8), sticky="nsew")
        expansion_frame.columnconfigure(0, weight=1)
        expansion_frame.rowconfigure(0, weight=1)

        self.expansion_canvas = tk.Canvas(
            expansion_frame, bg="#ffffff", highlightthickness=1, highlightbackground="#d0d7de"
        )
        self.expansion_canvas.grid(row=0, column=0, sticky="nsew")

        # --- Bottom Right: Bar Chart of Logged Roulettes by Duty Type ---
        type_frame = ttk.Labelframe(
            container, text="Logged Roulettes by Duty Type", padding=10
        )
        type_frame.grid(row=1, column=1, padx=(8, 0), sticky="nsew")
        type_frame.columnconfigure(0, weight=1)
        type_frame.rowconfigure(0, weight=1)

        self.type_canvas = tk.Canvas(
            type_frame, bg="#ffffff", highlightthickness=1, highlightbackground="#d0d7de"
        )
        self.type_canvas.grid(row=0, column=0, sticky="nsew")

    def _draw_horizontal_bar_chart(
        self,
        canvas: tk.Canvas,
        data: list[tuple[str, int, float]],
        bar_fill: str,
        empty_message: str,
    ) -> None:
        """Render a responsive horizontal bar chart on `canvas` with zero external libraries."""
        canvas.delete("all")
        width = canvas.winfo_width()
        height = canvas.winfo_height()

        # Fallback dimensions before the widget has been mapped on screen
        if width <= 1:
            width = 420
        if height <= 1:
            height = 280

        if not data:
            canvas.create_text(
                width // 2,
                height // 2,
                text=empty_message,
                fill="#57606a",
                font=("Segoe UI", 10),
            )
            return

        top_pad = 18
        bottom_pad = 18
        left_label_width = 135
        right_label_width = 95
        chart_left = left_label_width + 12
        chart_right = max(chart_left + 40, width - right_label_width)
        available_bar_width = chart_right - chart_left

        num_bars = len(data)
        usable_height = max(60, height - top_pad - bottom_pad)
        row_step = usable_height / num_bars
        bar_height = max(14.0, min(32.0, row_step * 0.62))
        max_count = max(count for _, count, _ in data)

        # Subtle vertical axis line
        canvas.create_line(
            chart_left, top_pad - 6, chart_left, height - bottom_pad + 6, fill="#d0d7de"
        )

        for idx, (label, count, share_pct) in enumerate(data):
            y_center = top_pad + row_step * (idx + 0.5)
            y0 = y_center - bar_height / 2
            y1 = y_center + bar_height / 2

            # Category label on the left
            display_label = label if len(label) <= 18 else f"{label[:17]}…"
            canvas.create_text(
                left_label_width,
                y_center,
                text=display_label,
                anchor="e",
                fill="#1f2328",
                font=("Segoe UI", 9, "bold"),
            )

            # Proportional bar width
            ratio = (count / max_count) if max_count > 0 else 0.0
            bar_len = max(4.0, ratio * available_bar_width)
            canvas.create_rectangle(
                chart_left,
                y0,
                chart_left + bar_len,
                y1,
                fill=bar_fill,
                outline="",
            )

            # Value and percentage callout on the right of each bar
            canvas.create_text(
                chart_left + bar_len + 8,
                y_center,
                text=f"{count} ({share_pct:.0f}%)",
                anchor="w",
                fill="#1f2328",
                font=("Segoe UI", 9),
            )

    def _redraw_charts(self) -> None:
        """Redraw both logged-roulette bar charts using the latest cached counts."""
        self._draw_horizontal_bar_chart(
            self.expansion_canvas,
            self._expansion_chart_data,
            bar_fill="#2563eb",
            empty_message="No logged roulettes yet to chart by expansion.",
        )
        self._draw_horizontal_bar_chart(
            self.type_canvas,
            self._type_chart_data,
            bar_fill="#0d9488",
            empty_message="No logged roulettes yet to chart by duty type.",
        )

    def _refresh_dashboard(self) -> None:
        """Compute roulette completion percentage and logged-roulette chart breakdowns."""
        all_roulettes = [r for duty in self.duty_list for r in duty.roulettes]
        total_roulettes = len(all_roulettes)
        completed_roulettes = sum(1 for r in all_roulettes if r.completion_status)

        completion_pct = (
            (completed_roulettes / total_roulettes * 100.0) if total_roulettes > 0 else 0.0
        )
        self.completion_rate_var.set(f"{completion_pct:.1f}%")
        self.completed_count_var.set(
            f"{completed_roulettes} / {total_roulettes} roulettes completed"
        )
        self.total_roulettes_var.set(f"{total_roulettes} logged roulette(s)")
        self.completion_bar["value"] = completion_pct

        # Count logged roulettes per expansion and duty type
        expansion_roulette_counts: Counter[str] = Counter()
        type_roulette_counts: Counter[str] = Counter()

        for duty in self.duty_list:
            run_count = len(duty.roulettes)
            if run_count > 0:
                expansion_roulette_counts[duty.expansion] += run_count
                type_roulette_counts[duty.duty_type] += run_count

        self._expansion_chart_data = [
            (
                expansion,
                count,
                (count / total_roulettes * 100.0) if total_roulettes > 0 else 0.0,
            )
            for expansion, count in expansion_roulette_counts.most_common()
        ]
        self._type_chart_data = [
            (
                duty_type,
                count,
                (count / total_roulettes * 100.0) if total_roulettes > 0 else 0.0,
            )
            for duty_type, count in type_roulette_counts.most_common()
        ]

        self._redraw_charts()

    def _build_bottom_bar(self, parent: ttk.Frame) -> None:
        """Build the bottom action bar containing the 'Save & Exit' button."""
        bottom_frame = ttk.Frame(parent)
        bottom_frame.grid(row=2, column=0, sticky="ew")
        bottom_frame.columnconfigure(0, weight=1)

        self.status_var = tk.StringVar(
            value=f"Loaded {len(self.duty_list)} duty record(s) from database."
        )
        ttk.Label(bottom_frame, textvariable=self.status_var).grid(row=0, column=0, sticky="w")

        self.save_exit_btn = ttk.Button(
            bottom_frame,
            text="Save & Exit",
            style="SaveExit.TButton",
            command=self.save_and_exit,
        )
        self.save_exit_btn.grid(row=0, column=1, sticky="e")

    def _bind_events(self) -> None:
        """Bind Tk virtual events, resize events, and trace callbacks."""
        # Selecting a row in Treeview triggers `<<TreeviewSelect>>` inside the Tk event loop
        self.duty_tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        # Pressing Enter inside the Title entry adds a duty
        self.title_entry.bind("<Return>", lambda _event: self.add_duty())
        # Updating the filter box refreshes the visible Treeview rows dynamically
        self.filter_var.trace_add("write", lambda *_args: self._refresh_duty_tree())
        # Redraw bar charts whenever either chart canvas resizes
        self.expansion_canvas.bind("<Configure>", lambda _event: self._redraw_charts())
        self.type_canvas.bind("<Configure>", lambda _event: self._redraw_charts())

    def _on_tree_select(self, _event: tk.Event) -> None:
        """Populate right-side form fields and roulette logs when a row is selected."""
        selection = self.duty_tree.selection()
        if not selection:
            return

        try:
            idx = int(selection[0])
        except ValueError:
            return

        if not (0 <= idx < len(self.duty_list)):
            return

        duty = self.duty_list[idx]
        self.selected_duty = duty

        self.title_var.set(duty.title)
        self.duty_type_var.set(duty.duty_type)
        self.expansion_var.set(duty.expansion)
        self._render_roulette_history(duty)
        self.status_var.set(f"Selected '{duty.title}'.")

    def _render_roulette_history(self, duty: Duty | None) -> None:
        """Display roulette entries for `duty` inside the read-only text widget."""
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", tk.END)

        if duty is None:
            self.log_text.insert(tk.END, "Select a duty on the left to view or log roulettes.")
        elif not duty.roulettes:
            self.log_text.insert(tk.END, f"No roulettes recorded yet for '{duty.title}'.")
        else:
            for idx, r in enumerate(duty.roulettes, start=1):
                status = "Completed" if r.completion_status else "Incomplete"
                note_part = f" — {r.notes}" if r.notes else ""
                self.log_text.insert(tk.END, f"{idx}. [{r.date.isoformat()}] {status}{note_part}\n")

        self.log_text.configure(state="disabled")

    def _refresh_duty_tree(self) -> None:
        """Rebuild Treeview rows from `self.duty_list` while preserving selection if possible."""
        previous_duty = self.selected_duty
        query = self.filter_var.get().strip().lower() if hasattr(self, "filter_var") else ""

        for item_id in self.duty_tree.get_children():
            self.duty_tree.delete(item_id)

        item_to_reselect: str | None = None

        for idx, duty in enumerate(self.duty_list):
            matches = (
                not query
                or query in duty.title.lower()
                or query in duty.duty_type.lower()
                or query in duty.expansion.lower()
            )
            if not matches:
                continue

            iid = str(idx)
            self.duty_tree.insert(
                "",
                tk.END,
                iid=iid,
                values=(duty.title, duty.duty_type, duty.expansion, len(duty.roulettes)),
            )
            if previous_duty is duty:
                item_to_reselect = iid

        if item_to_reselect is not None:
            self.duty_tree.unbind("<<TreeviewSelect>>")
            self.duty_tree.selection_set(item_to_reselect)
            self.duty_tree.see(item_to_reselect)
            self.duty_tree.bind("<<TreeviewSelect>>", self._on_tree_select)

    def _validate_duty_fields(self) -> tuple[str, str, str] | None:
        """Validate required Duty form fields and show `messagebox` errors on failure."""
        title = self.title_var.get().strip()
        duty_type = self.duty_type_var.get().strip()
        expansion = self.expansion_var.get().strip()

        if not title:
            messagebox.showwarning("Validation Error", "Title cannot be empty.")
            self.title_entry.focus_set()
            return None
        if not duty_type:
            messagebox.showwarning("Validation Error", "Duty Type cannot be empty.")
            self.duty_type_entry.focus_set()
            return None
        if not expansion:
            messagebox.showwarning("Validation Error", "Expansion cannot be empty.")
            self.expansion_entry.focus_set()
            return None

        return title, duty_type, expansion

    def add_duty(self) -> None:
        """Validate inputs and append a new `Duty` to `self.duty_list`."""
        validated = self._validate_duty_fields()
        if validated is None:
            return

        title, duty_type, expansion = validated

        for existing in self.duty_list:
            if existing.title.lower() == title.lower():
                messagebox.showerror(
                    "Duplicate Duty",
                    f"'{title}' already exists in the duty list.",
                )
                return

        try:
            new_duty = Duty(title=title, duty_type=duty_type, expansion=expansion)
        except ValueError as exc:
            messagebox.showerror("Invalid Duty Data", str(exc))
            return

        self.duty_list.append(new_duty)
        self.selected_duty = new_duty
        self._refresh_duty_tree()
        self._refresh_dashboard()
        self._render_roulette_history(new_duty)
        self.status_var.set(f"Added duty '{new_duty.title}'. Remember to Save & Exit.")

    def update_duty(self) -> None:
        """Update the currently selected `Duty` with values from the form."""
        if self.selected_duty is None:
            messagebox.showinfo("No Selection", "Select a duty in the list first to update it.")
            return

        validated = self._validate_duty_fields()
        if validated is None:
            return

        title, duty_type, expansion = validated

        for other in self.duty_list:
            if other is not self.selected_duty and other.title.lower() == title.lower():
                messagebox.showerror(
                    "Duplicate Duty",
                    f"Another duty already uses the title '{title}'.",
                )
                return

        try:
            self.selected_duty.title = title
            self.selected_duty.duty_type = duty_type
            self.selected_duty.expansion = expansion
        except ValueError as exc:
            messagebox.showerror("Invalid Duty Data", str(exc))
            return

        self._refresh_duty_tree()
        self._refresh_dashboard()
        self._render_roulette_history(self.selected_duty)
        self.status_var.set(f"Updated duty '{self.selected_duty.title}'.")

    def delete_duty(self) -> None:
        """Prompt for confirmation via `askyesno` and remove the selected duty."""
        if self.selected_duty is None:
            messagebox.showinfo("No Selection", "Select a duty in the list first to delete it.")
            return

        target = self.selected_duty
        confirmed = messagebox.askyesno(
            "Confirm Delete",
            f"Are you sure you want to delete '{target.title}' and its "
            f"{len(target.roulettes)} roulette record(s)?",
        )
        if not confirmed:
            return

        if target.db_id is not None:
            with get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM roulettes WHERE duty_id=?;", (target.db_id,))
                cursor.execute("DELETE FROM duties WHERE id=?;", (target.db_id,))
                conn.commit()

        self.duty_list.remove(target)
        self.selected_duty = None
        self.clear_form()
        self._refresh_duty_tree()
        self._refresh_dashboard()
        self.status_var.set(f"Deleted duty '{target.title}'.")

    def clear_form(self) -> None:
        """Reset form inputs, clear Treeview selection, and reset roulette pane."""
        self.selected_duty = None
        self.title_var.set("")
        self.duty_type_var.set("")
        self.expansion_var.set("")
        self.roulette_date_var.set(date.today().isoformat())
        self.completed_var.set(True)
        self.notes_var.set("")

        if self.duty_tree.selection():
            self.duty_tree.selection_remove(self.duty_tree.selection())

        self._render_roulette_history(None)
        self.title_entry.focus_set()
        self.status_var.set("Form cleared.")

    def log_roulette(self) -> None:
        """Validate roulette inputs and append a `Roulette` entry to the selected duty."""
        if self.selected_duty is None:
            messagebox.showwarning(
                "No Duty Selected",
                "Select a duty from the left list before logging a roulette.",
            )
            return

        raw_date = self.roulette_date_var.get().strip()
        if not raw_date:
            messagebox.showwarning("Validation Error", "Date cannot be empty (YYYY-MM-DD).")
            self.roulette_date_entry.focus_set()
            return

        try:
            parsed_date = date.fromisoformat(raw_date)
        except ValueError:
            messagebox.showerror(
                "Invalid Date",
                "Please enter a valid date in YYYY-MM-DD format.",
            )
            self.roulette_date_entry.focus_set()
            return

        if self.selected_duty.db_id is None:
            save_duty_data(self.duty_list)
            self._refresh_duty_tree()

        try:
            entry = Roulette(
                duty_id=self.selected_duty.db_id,
                date=parsed_date,
                completion_status=bool(self.completed_var.get()),
                notes=self.notes_var.get().strip(),
            )
            self.selected_duty.add_roulette(entry)
        except ValueError as exc:
            messagebox.showerror("Invalid Roulette Data", str(exc))
            return

        self.notes_var.set("")
        self._refresh_duty_tree()
        self._refresh_dashboard()
        self._render_roulette_history(self.selected_duty)
        self.status_var.set(f"Logged roulette for '{self.selected_duty.title}'.")

    def save_and_exit(self) -> None:
        """Persist all duties and roulettes via `save_duty_data()` and close the app."""
        try:
            save_duty_data(self.duty_list)
        except Exception as exc:  # noqa: BLE001 - surface DB/validation errors in GUI
            messagebox.showerror("Save Failed", f"Could not save data to database:\n{exc}")
            return

        self.root.destroy()

    def _on_close_window(self) -> None:
        """Confirm before closing via the window title bar button."""
        if messagebox.askyesno(
            "Save & Exit",
            "Save changes to the database before exiting?",
        ):
            self.save_and_exit()
        else:
            self.root.destroy()


def main() -> None:
    """Create the Tk root window and enter the main event loop."""
    root = tk.Tk()
    XIVRouletteTracker(root)
    root.mainloop()


if __name__ == "__main__":
    main()
