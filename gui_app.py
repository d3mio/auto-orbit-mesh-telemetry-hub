import sys
import time
import random
import threading
import queue
import numpy as np

import customtkinter as ctk

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# Configure CustomTkinter theme
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


class TelemetryDataGenerator(threading.Thread):
    def __init__(self, data_queue, stop_event):
        super().__init__()
        self.data_queue = data_queue
        self.stop_event = stop_event
        self.daemon = True
        
    def run(self):
        while not self.stop_event.is_set():
            timestamp = time.strftime('%H:%M:%S')
            # Generate metrics
            req_rate = random.randint(1200, 4800)
            latency_p99 = round(random.uniform(12.5, 98.4), 2)
            error_rate = round(random.uniform(0.01, 0.45), 3)
            cost_burn = round(random.uniform(45.0, 120.0), 2)
            
            # Heatmap data (10 nodes, 5 metrics)
            heatmap = np.random.exponential(scale=20.0, size=(5, 10))
            
            packet = {
                'time': timestamp,
                'req_rate': req_rate,
                'latency_p99': latency_p99,
                'error_rate': error_rate,
                'cost_burn': cost_burn,
                'heatmap': heatmap
            }
            
            try:
                self.data_queue.put_nowait(packet)
            except queue.Full:
                pass
                
            time.sleep(1.0)


class OrbitDashboard(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        self.title("Orbit Mesh Telemetry & Cost Analytics Dashboard")
        self.geometry("1400x850")
        self.minsize(1200, 750)
        
        # State variables
        self.budget_limit = 500.0
        self.alert_active = False
        self.total_cost_accumulated = 1420.50
        
        # Threading & Queue
        self.data_queue = queue.Queue(maxsize=100)
        self.stop_event = threading.Event()
        self.generator = TelemetryDataGenerator(self.data_queue, self.stop_event)
        
        # History buffers for charts
        self.time_history = []
        self.latency_history = []
        self.req_history = []
        
        # Build UI layout
        self._setup_layout()
        self._setup_charts()
        
        # Start data background thread
        self.generator.start()
        
        # Start GUI polling loop
        self.after(100, self._poll_data_queue)
        
    def _setup_layout(self):
        # Grid weight configuration
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # 1. Top Header Bar
        self.header_frame = ctk.CTkFrame(self, height=65, corner_radius=0, fg_color=("#1a1a1a", "#111111"))
        self.header_frame.grid(row=0, column=0, sticky="nsew")
        self.header_frame.grid_columnconfigure(3, weight=1)
        
        self.logo_label = ctk.CTkLabel(self.header_frame, text="⬡ ORBIT MESH", font=ctk.CTkFont(size=20, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=15)
        
        self.status_badge = ctk.CTkLabel(self.header_frame, text=" ● SYSTEM NOMINAL ", text_color="#2ecc71", font=ctk.CTkFont(size=12, weight="bold"))
        self.status_badge.grid(row=0, column=1, padx=10, pady=15)
        
        self.cluster_label = ctk.CTkLabel(self.header_frame, text="Active Region: us-east-1 (Primary) | Mesh v2.4.1", text_color="gray70", font=ctk.CTkFont(size=12))
        self.cluster_label.grid(row=0, column=2, padx=10, pady=15)
        
        self.export_btn = ctk.CTkButton(self.header_frame, text="Export Snapshot", width=130, command=self._export_snapshot)
        self.export_btn.grid(row=0, column=4, padx=20, pady=15)
        
        # 2. Main Content Split Pane
        self.main_container = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.grid(row=1, column=0, sticky="nsew", padx=15, pady=15)
        self.main_container.grid_rowconfigure(1, weight=1)
        self.main_container.grid_columnconfigure(0, weight=3)
        self.main_container.grid_columnconfigure(1, weight=1)
        
        # --- KPI Top Strip --- 
        self.kpi_frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.kpi_frame.grid(row=0, column=0, columnspan=2, sticky="nsew", pady=(0, 15))
        for i in range(4):
            self.kpi_frame.grid_columnconfigure(i, weight=1)
            
        self.kpi_cards = []
        kpi_configs = [
            ("REQUEST RATE", "0 req/s", "#3498db"),
            ("P99 LATENCY", "0.0 ms", "#e67e22"),
            ("ERROR RATE", "0.00 %", "#e74c3c"),
            ("CURRENT BURN", "$0.00 /h", "#9b59b6")
        ]
        for i, (title, val, color) in enumerate(kpi_configs):
            card = ctk.CTkFrame(self.kpi_frame, fg_color=("#2b2b2b", "#1f1f1f"), corner_radius=8)
            card.grid(row=0, column=i, sticky="nsew", padx=5)
            
            lbl_title = ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=11, weight="bold"), text_color="gray60")
            lbl_title.pack(anchor="w", padx=15, pady=(10, 0))
            
            lbl_val = ctk.CTkLabel(card, text=val, font=ctk.CTkFont(size=22, weight="bold"), text_color=color)
            lbl_val.pack(anchor="w", padx=15, pady=(5, 12))
            
            self.kpi_cards.append(lbl_val)
            
        # --- Left Column: Analytics & Visualizations --- 
        self.left_pane = ctk.CTkFrame(self.main_container, fg_color=("#2b2b2b", "#1f1f1f"), corner_radius=10)
        self.left_pane.grid(row=1, column=0, sticky="nsew", padx=(0, 10))
        self.left_pane.grid_rowconfigure(0, weight=1)
        self.left_pane.grid_rowconfigure(1, weight=1)
        self.left_pane.grid_columnconfigure(0, weight=1)
        
        # --- Right Column: Controls, Budgets & Log Stream --- 
        self.right_pane = ctk.CTkFrame(self.main_container, fg_color=("#2b2b2b", "#1f1f1f"), corner_radius=10)
        self.right_pane.grid(row=1, column=1, sticky="nsew", padx=(10, 0))
        self.right_pane.grid_rowconfigure(3, weight=1)
        self.right_pane.grid_columnconfigure(0, weight=1)
        
        # Budget Alerting Controls
        self.budget_frame = ctk.CTkFrame(self.right_pane, fg_color="transparent")
        self.budget_frame.grid(row=0, column=0, sticky="nsew", padx=15, pady=15)
        
        self.budget_title = ctk.CTkLabel(self.budget_frame, text="Cost & Budget Governance", font=ctk.CTkFont(size=14, weight="bold"))
        self.budget_title.pack(anchor="w", pady=(0, 10))
        
        self.slider_label = ctk.CTkLabel(self.budget_frame, text=f"Hourly Alert Threshold: ${self.budget_limit:.1f0}/h", font=ctk.CTkFont(size=12))
        self.slider_label.pack(anchor="w", pady=(0, 5))
        
        self.budget_slider = ctk.CTkSlider(self.budget_frame, from_=50, to=1000, number_of_steps=19, command=self._on_slider_change)
        self.budget_slider.set(self.budget_limit)
        self.budget_slider.pack(fill="x", pady=(0, 15))
        
        self.accumulated_cost_label = ctk.CTkLabel(self.budget_frame, text=f"Accumulated Cost (24h): ${self.total_cost_accumulated:,.2f}", font=ctk.CTkFont(size=12, weight="bold"), text_color="#3498db")
        self.accumulated_cost_label.pack(anchor="w", pady=(0, 10))
        
        # Action Control Buttons
        self.action_frame = ctk.CTkFrame(self.right_pane, fg_color="transparent")
        self.action_frame.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 15))
        
        self.btn_scale = ctk.CTkButton(self.action_frame, text="Scale Mesh Pods (+5)", fg_color="#2980b9", hover_color="#3498db", command=self._action_scale)
        self.btn_scale.pack(fill="x", pady=5)
        
        self.btn_drain = ctk.CTkButton(self.action_frame, text="Drain Faulty Nodes", fg_color="#c0392b", hover_color="#e74c3c", command=self._action_drain)
        self.btn_drain.pack(fill="x", pady=5)
        
        # Alert Banner
        self.alert_frame = ctk.CTkFrame(self.right_pane, fg_color="#c0392b", corner_radius=6)
        self.alert_frame.grid(row=2, column=0, sticky="nsew", padx=15, pady=(0, 15))
        self.alert_label = ctk.CTkLabel(self.alert_frame, text="STATUS: BUDGET NORMAL", font=ctk.CTkFont(size=12, weight="bold"), text_color="white")
        self.alert_label.pack(padx=10, pady=8)
        
        # Live Telemetry Log Stream
        self.log_frame = ctk.CTkFrame(self.right_pane, fg_color=("#1e1e1e", "#151515"), corner_radius=6)
        self.log_frame.grid(row=3, column=0, sticky="nsew", padx=15, pady=(0, 15))
        
        self.log_title = ctk.CTkLabel(self.log_frame, text="Live Mesh Event Stream", font=ctk.CTkFont(size=12, weight="bold"), text_color="gray70")
        self.log_title.pack(anchor="w", padx=10, pady=(8, 4))
        
        self.log_textbox = ctk.CTkTextbox(self.log_frame, font=ctk.CTkFont(family="Courier", size=11), text_color="#2ecc71", fg_color="transparent")
        self.log_textbox.pack(fill="both", expand=True, padx=5, pady=(0, 5))
        self.log_textbox.insert("0.0", "[INIT] Orbit telemetry mesh collector online.\n[INFO] Establishing gRPC tunnels...\n")
        self.log_textbox.configure(state="disabled")

    def _setup_charts(self):
        # Setup Matplotlib dark theme style
        plt.style.use('dark_background')
        
        # Top Chart: Line Chart (Latency & Throughput)
        self.fig_line, self.ax_line = plt.subplots(figsize=(6, 2.8), dpi=100)
        self.fig_line.patch.set_facecolor('#1f1f1f')
        self.ax_line.set_facecolor('#1f1f1f')
        
        self.ax_line.tick_params(colors='gray', labelsize=8)
        self.ax_line.spines['top'].set_visible(False)
        self.ax_line.spines['right'].set_visible(False)
        self.ax_line.spines['left'].set_color('#444444')
        self.ax_line.spines['bottom'].set_color('#444444')
        self.ax_line.grid(True, color='#333333', linestyle='--', alpha=0.5)
        
        self.canvas_line = FigureCanvasTkAgg(self.fig_line, master=self.left_pane)
        self.canvas_line.get_tk_widget().grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        
        # Bottom Chart: Heatmap (Node Latency Distribution)
        self.fig_heat, self.ax_heat = plt.subplots(figsize=(6, 2.8), dpi=100)
        self.fig_heat.patch.set_facecolor('#1f1f1f')
        self.ax_heat.set_facecolor('#1f1f1f')
        
        self.ax_heat.tick_params(colors='gray', labelsize=8)
        self.ax_heat.set_title("Mesh Node Latency Matrix (ms)", color="gray", fontsize=10, pad=4)
        
        self.canvas_heat = FigureCanvasTkAgg(self.fig_heat, master=self.left_pane)
        self.canvas_heat.get_tk_widget().grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
        
        self.fig_line.tight_layout()
        self.fig_heat.tight_layout()

    def _on_slider_change(self, value):
        self.budget_limit = float(value)
        self.slider_label.configure(text=f"Hourly Alert Threshold: ${self.budget_limit:.0f}/h")

    def _action_scale(self):
        self._append_log("[ACTION] Scaling mesh pods (+5 replicas deployed in us-east-1)...")

    def _action_drain(self):
        self._append_log("[WARN] Draining faulty node group 'worker-gpu-node-04'...")

    def _export_snapshot(self):
        self._append_log("[INFO] Telemetry analytics snapshot exported successfully to /var/log/orbit/")
        
    def _append_log(self, text):
        self.log_textbox.configure(state="normal")
        self.log_textbox.insert("end", f"{time.strftime('%H:%M:%S')} {text}\n")
        self.log_textbox.see("end")
        self.log_textbox.configure(state="disabled")

    def _poll_data_queue(self):
        try:
            while True:
                packet = self.data_queue.get_nowait()
                self._update_ui_with_packet(packet)
        except queue.Empty:
            pass
        
        # Schedule next poll
        self.after(200, self._poll_data_queue)

    def _update_ui_with_packet(self, pkt):
        # Update KPI cards
        self.kpi_cards[0].configure(text=f"{pkt['req_rate']:,} req/s")
        self.kpi_cards[1].configure(text=f"{pkt['latency_p99']} ms")
        self.kpi_cards[2].configure(text=f"{pkt['error_rate']:.2f} %")
        self.kpi_cards[3].configure(text=f"${pkt['cost_burn']:.2f} /h")
        
        # Check budget alert
        if pkt['cost_burn'] > self.budget_limit:
            self.alert_frame.configure(fg_color="#e74c3c")
            self.alert_label.configure(text=f"ALERT: BUDGET EXCEEDED (${pkt['cost_burn']}/h)")
            if not self.alert_active:
                self._append_log(f"[ALERT] Cost burn rate ${pkt['cost_burn']}/h breached threshold!")
                self.alert_active = True
        else:
            self.alert_frame.configure(fg_color="#27ae60")
            self.alert_label.configure(text="STATUS: BUDGET NORMAL")
            self.alert_active = False
            
        # Accumulate costs
        self.total_cost_accumulated += pkt['cost_burn'] / 3600.0
        self.accumulated_cost_label.configure(text=f"Accumulated Cost (24h): ${self.total_cost_accumulated:,.2f}")

        # Update history buffers
        self.time_history.append(pkt['time'])
        self.latency_history.append(pkt['latency_p99'])
        self.req_history.append(pkt['req_rate'] / 100.0) # scaled for display
        
        if len(self.time_history) > 20:
            self.time_history.pop(0)
            self.latency_history.pop(0)
            self.req_history.pop(0)
            
        # Redraw Line Chart
        self.ax_line.clear()
        self.ax_line.set_facecolor('#1f1f1f')
        self.ax_line.plot(self.time_history, self.latency_history, color='#e67e22', marker='o', linewidth=2, label='P99 Latency (ms)')
        self.ax_line.plot(self.time_history, self.req_history, color='#3498db', marker='s', linewidth=2, label='Throughput (req/s ÷100)')
        self.ax_line.tick_params(colors='gray', labelsize=8)
        self.ax_line.spines['top'].set_visible(False)
        self.ax_line.spines['right'].set_visible(False)
        self.ax_line.spines['left'].set_color('#444444')
        self.ax_line.spines['bottom'].set_color('#444444')
        self.ax_line.grid(True, color='#333333', linestyle='--', alpha=0.5)
        self.ax_line.legend(loc='upper left', fontsize=8, facecolor='#1f1f1f', edgecolor='none')
        self.fig_line.autofmt_xdate()
        self.canvas_line.draw()
        
        # Redraw Heatmap
        self.ax_heat.clear()
        self.ax_heat.set_facecolor('#1f1f1f')
        cax = self.ax_heat.imshow(pkt['heatmap'], cmap='inferno', aspect='auto', interpolation='nearest')
        self.ax_heat.set_title("Mesh Node Latency Matrix (ms)", color="gray", fontsize=10, pad=4)
        self.ax_heat.tick_params(colors='gray', labelsize=8)
        self.canvas_heat.draw()

    def destroy(self):
        self.stop_event.set()
        super().destroy()


if __name__ == "__main__":
    app = OrbitDashboard()
    app.mainloop()
