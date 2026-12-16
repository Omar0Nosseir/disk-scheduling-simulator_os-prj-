"""
Disk Scheduling Algorithms Simulator
Algorithms: FCFS, SSTF, SCAN, C-SCAN

Run:
    pip install -r requirements.txt
    python disk_scheduling_simulator.py

Notes:
- Cylinders are numbered from 0 to disk_size - 1.
- SCAN and C-SCAN use the selected initial direction.
- SCAN travels to the physical end before reversing (unless all requests
  have already been served in that direction).
- C-SCAN travels to the end, jumps to the opposite end, and continues
  in the same direction. The wrap-around jump is included in head movement.
- Estimated seek time = total head movement * seek_time_per_cylinder.
- Estimated rotational latency = request_count * average_rotational_latency.
- Estimated total access time = estimated seek time + estimated rotational
  latency. These are simplified estimates, not hardware measurements.
"""

import random
import tkinter as tk
from tkinter import ttk, messagebox

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure


def parse_requests(text, disk_size):
    """Parse comma- or space-separated cylinder numbers and validate them."""
    parts = text.replace(",", " ").split()
    if not parts:
        raise ValueError("Enter at least one disk request.")
    try:
        requests = [int(part) for part in parts]
    except ValueError:
        raise ValueError("Requests must be whole numbers separated by commas or spaces.")
    invalid = [r for r in requests if not 0 <= r < disk_size]
    if invalid:
        raise ValueError(
            f"Every request must be between 0 and {disk_size - 1}. "
            f"Invalid value(s): {invalid}"
        )
    return requests


def total_movement(path):
    return sum(abs(path[i] - path[i - 1]) for i in range(1, len(path)))


def fcfs(requests, head, disk_size, direction):
    return [head] + list(requests)


def sstf(requests, head, disk_size, direction):
    pending = list(requests)
    path = [head]
    current = head
    while pending:
        # min() is stable: ties are resolved by original request order.
        next_request = min(pending, key=lambda r: abs(r - current))
        pending.remove(next_request)
        path.append(next_request)
        current = next_request
    return path


def scan(requests, head, disk_size, direction):
    lower = sorted(r for r in requests if r < head)
    higher = sorted(r for r in requests if r >= head)
    path = [head]

    if direction == "Right":
        path.extend(higher)
        if lower:
            if path[-1] != disk_size - 1:
                path.append(disk_size - 1)
            path.extend(reversed(lower))
    else:
        path.extend(reversed(lower))
        if higher:
            if path[-1] != 0:
                path.append(0)
            path.extend(higher)

    return path


def cscan(requests, head, disk_size, direction):
    lower = sorted(r for r in requests if r < head)
    higher = sorted(r for r in requests if r >= head)
    path = [head]

    if direction == "Right":
        path.extend(higher)
        if lower:
            if path[-1] != disk_size - 1:
                path.append(disk_size - 1)
            # Circular return is counted as physical head movement.
            path.append(0)
            path.extend(lower)
    else:
        path.extend(reversed(lower))
        if higher:
            if path[-1] != 0:
                path.append(0)
            path.append(disk_size - 1)
            path.extend(reversed(higher))

    return path


ALGORITHMS = {
    "FCFS": fcfs,
    "SSTF": sstf,
    "SCAN": scan,
    "C-SCAN": cscan,
}


class DiskSchedulingApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Disk Scheduling Algorithms Simulator")
        self.root.geometry("1100x760")
        self.root.minsize(900, 650)

        self.disk_size = tk.StringVar(value="200")
        self.head = tk.StringVar(value="53")
        self.requests = tk.StringVar(value="98, 183, 37, 122, 14, 124, 65, 67")
        self.direction = tk.StringVar(value="Right")
        self.seek_rate = tk.StringVar(value="0.1")
        self.rot_latency = tk.StringVar(value="4.2")
        self.algorithm = tk.StringVar(value="All algorithms")

        self.results = {}
        self._build_ui()
        self.run_simulation()

    def _build_ui(self):
        outer = ttk.Frame(self.root, padding=12)
        outer.pack(fill=tk.BOTH, expand=True)

        title = ttk.Label(
            outer,
            text="Disk Scheduling Algorithms Simulator",
            font=("Arial", 18, "bold"),
        )
        title.pack(anchor="w", pady=(0, 10))

        controls = ttk.LabelFrame(outer, text="Simulation settings", padding=10)
        controls.pack(fill=tk.X)

        fields = [
            ("Disk cylinders (0 to N-1)", self.disk_size, 14),
            ("Initial head position", self.head, 14),
            ("Requests (comma/space separated)", self.requests, 42),
            ("Seek time per cylinder (ms)", self.seek_rate, 14),
            ("Average rotational latency (ms/request)", self.rot_latency, 14),
        ]
        for idx, (label, variable, width) in enumerate(fields):
            row = idx // 3
            col = (idx % 3) * 2
            ttk.Label(controls, text=label).grid(row=row, column=col, sticky="w", padx=5, pady=5)
            ttk.Entry(controls, textvariable=variable, width=width).grid(
                row=row, column=col + 1, sticky="ew", padx=5, pady=5
            )

        ttk.Label(controls, text="Initial direction").grid(
            row=1, column=4, sticky="w", padx=5, pady=5
        )
        ttk.Combobox(
            controls, textvariable=self.direction, values=["Right", "Left"],
            state="readonly", width=11
        ).grid(row=1, column=5, sticky="w", padx=5, pady=5)

        controls.columnconfigure(1, weight=1)
        controls.columnconfigure(3, weight=1)

        actions = ttk.Frame(outer)
        actions.pack(fill=tk.X, pady=8)
        ttk.Button(actions, text="Run simulation", command=self.run_simulation).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(actions, text="Generate random requests", command=self.generate_random).pack(side=tk.LEFT, padx=6)
        ttk.Label(actions, text="Show algorithm:").pack(side=tk.LEFT, padx=(18, 5))
        selector = ttk.Combobox(
            actions, textvariable=self.algorithm,
            values=["All algorithms", "FCFS", "SSTF", "SCAN", "C-SCAN"],
            state="readonly", width=17
        )
        selector.pack(side=tk.LEFT)
        selector.bind("<<ComboboxSelected>>", lambda _event: self.update_display())

        results_frame = ttk.LabelFrame(outer, text="Performance comparison", padding=8)
        results_frame.pack(fill=tk.X, pady=(0, 8))

        columns = ("algorithm", "order", "movement", "avg", "seek", "rotation", "total")
        self.tree = ttk.Treeview(results_frame, columns=columns, show="headings", height=5)
        headings = {
            "algorithm": "Algorithm",
            "order": "Service order",
            "movement": "Total movement",
            "avg": "Avg. movement/request",
            "seek": "Est. seek time (ms)",
            "rotation": "Rotational latency (ms)",
            "total": "Est. total time (ms)",
        }
        widths = {
            "algorithm": 85, "order": 250, "movement": 110, "avg": 125,
            "seek": 125, "rotation": 135, "total": 130,
        }
        for col in columns:
            self.tree.heading(col, text=headings[col])
            self.tree.column(col, width=widths[col], anchor="center")
        self.tree.pack(fill=tk.X)

        self.best_label = ttk.Label(results_frame, text="", font=("Arial", 10, "bold"))
        self.best_label.pack(anchor="w", pady=(7, 0))

        chart_frame = ttk.LabelFrame(outer, text="Disk head movement", padding=6)
        chart_frame.pack(fill=tk.BOTH, expand=True)
        self.figure = Figure(figsize=(9, 4.2), dpi=100)
        self.ax = self.figure.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.figure, master=chart_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        note = (
            "Interpretation: average movement = total head movement / number of requests. "
            "Time values are estimates based on the settings above."
        )
        ttk.Label(outer, text=note, foreground="#555").pack(anchor="w", pady=(7, 0))

    def generate_random(self):
        try:
            size = int(self.disk_size.get())
            if size < 2:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid disk size", "Disk size must be an integer greater than 1.")
            return
        count = min(8, size)
        values = random.sample(range(size), count)
        self.requests.set(", ".join(map(str, values)))
        self.run_simulation()

    def run_simulation(self):
        try:
            size = int(self.disk_size.get())
            head = int(self.head.get())
            seek_rate = float(self.seek_rate.get())
            rotation = float(self.rot_latency.get())
            if size < 2:
                raise ValueError("Disk size must be at least 2.")
            if not 0 <= head < size:
                raise ValueError(f"Head position must be between 0 and {size - 1}.")
            if seek_rate < 0 or rotation < 0:
                raise ValueError("Time values cannot be negative.")
            requests = parse_requests(self.requests.get(), size)
        except ValueError as exc:
            messagebox.showerror("Invalid input", str(exc))
            return

        self.results = {}
        for name, function in ALGORITHMS.items():
            path = function(requests, head, size, self.direction.get())
            movement = total_movement(path)
            avg = movement / len(requests)
            seek_ms = movement * seek_rate
            rotation_ms = len(requests) * rotation
            self.results[name] = {
                "path": path,
                "movement": movement,
                "average": avg,
                "seek_ms": seek_ms,
                "rotation_ms": rotation_ms,
                "total_ms": seek_ms + rotation_ms,
            }

        best = min(self.results, key=lambda name: self.results[name]["movement"])
        self.best_label.config(
            text=f"Lowest total head movement for this input: {best} "
                 f"({self.results[best]['movement']} cylinders)."
        )
        self.update_display()

    def update_display(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        selected = self.algorithm.get()
        names = list(ALGORITHMS) if selected == "All algorithms" else [selected]
        for name in names:
            if name not in self.results:
                continue
            result = self.results[name]
            service_order = " → ".join(map(str, result["path"][1:]))
            self.tree.insert(
                "", tk.END,
                values=(
                    name,
                    service_order,
                    f"{result['movement']}",
                    f"{result['average']:.2f}",
                    f"{result['seek_ms']:.2f}",
                    f"{result['rotation_ms']:.2f}",
                    f"{result['total_ms']:.2f}",
                ),
            )

        self.ax.clear()
        for name in names:
            if name not in self.results:
                continue
            path = self.results[name]["path"]
            x_positions = list(range(len(path)))
            self.ax.plot(x_positions, path, marker="o", linewidth=1.8, label=name)
            for x, y in zip(x_positions, path):
                self.ax.annotate(str(y), (x, y), textcoords="offset points", xytext=(0, 7),
                                 ha="center", fontsize=7)

        self.ax.set_title("Head position at each movement step")
        self.ax.set_xlabel("Movement step")
        self.ax.set_ylabel("Cylinder number")
        self.ax.grid(True, alpha=0.3)
        if names:
            self.ax.legend()
        self.figure.tight_layout()
        self.canvas.draw()


def main():
    root = tk.Tk()
    try:
        style = ttk.Style()
        if "clam" in style.theme_names():
            style.theme_use("clam")
    except tk.TclError:
        pass
    DiskSchedulingApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
