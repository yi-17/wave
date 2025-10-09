"""
wave_phased_array_gui.py

Full-featured Python port of the MATLAB Phased Array Water Wave GUI.
Author: Converted for user by ChatGPT

Dependencies:
    numpy, matplotlib, PyQt5

Run:
    python wave_phased_array_gui.py
"""

import sys
import numpy as np
from PyQt5 import QtCore, QtWidgets
from PyQt5.QtGui import QIntValidator
from PyQt5.QtCore import Qt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401
import matplotlib
import time

matplotlib.use('Qt5Agg')


class WavePhasedArrayGUI(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()

        # ---------- Default parameters (match MATLAB defaults) ----------
        self.Omega = 2 * np.pi * 2
        self.K = 2 * np.pi * 0.8
        self.A = 10.0
        self.Diffphase = 2 * np.pi * -0.02
        self.NumSources = 20
        self.Disofparticles = 0.5
        self.xlimVal = 20
        self.ylimVal = 20
        self.Nx = 300
        self.Ny = 300
        self.Nmax = 200  # 预分配最大声源数，运行时按需切片
        self.dt = 0.03
        self.curTime = 0.0
        self.ZCap = 1.2 * self.A
        self.running = False

        # Create grid (float32 以减小内存与带宽)
        self.x = np.linspace(-self.xlimVal, self.xlimVal, self.Nx, dtype=np.float32)
        self.y = np.linspace(-self.ylimVal, self.ylimVal, self.Ny, dtype=np.float32)
        self.X, self.Y = np.meshgrid(self.x, self.y)
        self.X = self.X.astype(np.float32, copy=False)
        self.Y = self.Y.astype(np.float32, copy=False)

        # 预计算所有可能声源的几何量与索引（与 NumSources 解耦，提升动画性能）
        xs_all = (np.arange(self.Nmax, dtype=np.float32) - (self.Nmax - 1) / 2.0) * np.float32(self.Disofparticles)
        self.Xexp_all = self.X[..., None] - xs_all[None, None, :]       # (Ny,Nx,Nmax)
        self.Yexp_all = self.Y[..., None]
        rho_all = np.hypot(self.Xexp_all, self.Yexp_all).astype(np.float32)
        np.maximum(rho_all, np.float32(1e-9), out=rho_all)
        self.rho_all = rho_all
        self.jj_all = np.arange(self.Nmax, dtype=np.float32)[None, None, :]

        # 复用缓存
        self.tmp_arg = np.empty((self.Ny, self.Nx, self.Nmax), dtype=np.float32)
        self.tmp_Z3  = np.empty((self.Ny, self.Nx, self.Nmax), dtype=np.float32)
        self.Z_full  = np.zeros_like(self.X, dtype=np.float32)

        # GUI init
        self.init_ui()

        # Timer
        self.timer = QtCore.QTimer()
        self.timer.setInterval(int(self.dt * 1000))
        try:
            self.timer.setTimerType(Qt.PreciseTimer)
        except Exception:
            pass
        self.timer.timeout.connect(self.timer_step)

        # Initial render
        self.render_frame()

    # ---------------- numeric helpers ----------------
    def precompute_rho_theta(self, X, Y, N, Dis):
        Ny_, Nx_ = X.shape
        rho = np.zeros((Ny_, Nx_, N))
        theta = np.zeros((Ny_, Nx_, N))
        for ii in range(N):
            xs = (ii - (N - 1) / 2.0) * Dis
            dx = X - xs
            dy = Y
            r = np.hypot(dx, dy)
            t = np.arctan2(dy, dx)
            theta[:, :, ii] = t
            rho[:, :, ii] = np.maximum(r, 1e-9)
        return rho, theta

    def compute_wave_field(self, t):
        Ns = self.NumSources
        # jj shape (1,1,Ns)
        jj = np.arange(Ns).reshape(1, 1, Ns)
        phase = self.Diffphase * jj
        arg = self.Omega * t - self.K * self.rho + phase
        Z3 = self.A * np.cos(arg) / self.rho
        Z = np.sum(Z3, axis=2)
        Z = np.clip(Z, -self.ZCap, self.ZCap)
        return Z

    # ---------------- UI ----------------
    def init_ui(self):
        self.setWindowTitle("Phased Array Water Wave GUI (Python port)")
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        layout = QtWidgets.QHBoxLayout(central)

        # Left: matplotlib figure (3D + 2D)
        fig = Figure(figsize=(8, 6))
        self.canvas = FigureCanvas(fig)
        layout.addWidget(self.canvas, stretch=3)
        self.fig = fig

        # Two axes: 3D top, 2D bottom
        self.ax3d = fig.add_subplot(2, 1, 1, projection='3d')
        self.ax2d = fig.add_subplot(2, 1, 2)

        # Initialize 3D artists（只创建一次，后续更新/替换）
        self.surf_collection = self.ax3d.plot_surface(self.X, self.Y, np.zeros_like(self.X), cmap='viridis', edgecolor='none', antialiased=False)
        # section lines on 3D
        self.section_line_h, = self.ax3d.plot(self.x, np.zeros_like(self.x), np.zeros_like(self.x), color='red', linewidth=2)
        self.section_line_v, = self.ax3d.plot(np.zeros_like(self.y), self.y, np.zeros_like(self.y), color='blue', linewidth=2)
        # prebuilt planes (base meshes)
        self.sxY_base, self.szY_base = np.meshgrid(self.x, np.linspace(-2*self.A, 2*self.A, 50, dtype=np.float32))
        self.syY_base = np.zeros_like(self.sxY_base, dtype=np.float32)
        self.planeY = self.ax3d.plot_surface(self.sxY_base, self.syY_base, self.szY_base, alpha=0.18, edgecolor='none', color='red')
        self.planeY.set_visible(False)
        self.syX_base, self.szX_base = np.meshgrid(self.y, np.linspace(-2*self.A, 2*self.A, 50, dtype=np.float32))
        self.sxX_base = np.zeros_like(self.syX_base, dtype=np.float32)
        self.planeX = self.ax3d.plot_surface(self.sxX_base, self.syX_base, self.szX_base, alpha=0.18, edgecolor='none', color='blue')
        self.planeX.set_visible(False)
        self.lineHY, = self.ax2d.plot(self.x, np.zeros_like(self.x), 'r-', linewidth=1.5, label='Y-slice (Z(x, y0))')
        self.lineVX, = self.ax2d.plot(self.y, np.zeros_like(self.y), 'b-', linewidth=1.5, label='X-slice (Z(x0, y))')
        self.ax2d.set_title('Cross-section slice (linked to 3D view)')
        self.ax2d.set_xlabel('x / y (m)')
        self.ax2d.set_ylabel('Amplitude (m)')
        self.ax2d.grid(True)
        self.ax2d.legend(loc='best')

        # Improve 3D initial view
        self.ax3d.set_xlabel('x (m)')
        self.ax3d.set_ylabel('y (m)')
        self.ax3d.set_zlabel('Amplitude (m)')
        self.ax3d.set_title('Phased Array Wave Field (3D)')
        self.ax3d.view_init(elev=30, azim=30)
        self.ax3d.set_zlim(-self.ZCap, self.ZCap)

        # Right: control panel
        ctrl_panel = QtWidgets.QFrame()
        ctrl_layout = QtWidgets.QVBoxLayout(ctrl_panel)
        layout.addWidget(ctrl_panel, stretch=1)

        # --- sliders and controls (replicating MATLAB layout) ---
        # Omega slider
        self.omega_slider, self.omega_label = self.add_slider(ctrl_layout, 'ω (Omega)', self.Omega, 0.0, 50.0, self.omega_changed)
        # K slider
        self.k_slider, self.k_label = self.add_slider(ctrl_layout, 'k', self.K, 0.0, 10.0, self.k_changed)
        # A slider
        self.A_slider, self.A_label = self.add_slider(ctrl_layout, 'A', self.A, 1.0, 30.0, self.A_changed)
        # Diffphase slider
        self.phase_slider, self.phase_label = self.add_slider(ctrl_layout, 'Δφ', self.Diffphase, -2*np.pi, 2*np.pi, self.phase_changed)

        # N (NumSources) edit
        n_label = QtWidgets.QLabel("N (NumSources)")
        ctrl_layout.addWidget(n_label)
        self.n_edit = QtWidgets.QLineEdit(str(self.NumSources))
        self.n_edit.setValidator(QIntValidator(1, 200))
        self.n_edit.editingFinished.connect(self.n_changed)
        ctrl_layout.addWidget(self.n_edit)

        # Time slider
        self.t_slider, self.t_label = self.add_slider(ctrl_layout, 't', self.curTime, 0.0, 100.0, self.t_changed)

        # Section X slider (for vertical line)
        self.sectionx_slider = QtWidgets.QSlider(Qt.Horizontal)
        self.sectionx_slider.setMinimum(0)
        self.sectionx_slider.setMaximum(1000)
        self.sectionx_slider.setValue(500)
        self.sectionx_slider.valueChanged.connect(self.sectionx_changed)
        ctrl_layout.addWidget(QtWidgets.QLabel("Section X"))
        ctrl_layout.addWidget(self.sectionx_slider)
        self.sectionx_text = QtWidgets.QLabel("X = 0.00 m")
        ctrl_layout.addWidget(self.sectionx_text)

        # Section Y slider (for horizontal line)
        self.sectiony_slider = QtWidgets.QSlider(Qt.Horizontal)
        self.sectiony_slider.setMinimum(0)
        self.sectiony_slider.setMaximum(1000)
        self.sectiony_slider.setValue(500)
        self.sectiony_slider.valueChanged.connect(self.sectiony_changed)
        ctrl_layout.addWidget(QtWidgets.QLabel("Section Y"))
        ctrl_layout.addWidget(self.sectiony_slider)
        self.sectiony_text = QtWidgets.QLabel("Y = 0.00 m")
        ctrl_layout.addWidget(self.sectiony_text)

        # Zcap slider
        self.zcap_slider, self.zcap_label = self.add_slider(ctrl_layout, 'Z_cap', self.ZCap, 0.0, 3*self.A, self.zcap_changed)

        # Buttons to toggle section planes
        self.sectionY_btn = QtWidgets.QPushButton("Show Y-Section Plane")
        self.sectionY_btn.setCheckable(True)
        self.sectionY_btn.clicked.connect(self.toggle_section_plane_y)
        ctrl_layout.addWidget(self.sectionY_btn)

        self.sectionX_btn = QtWidgets.QPushButton("Show X-Section Plane")
        self.sectionX_btn.setCheckable(True)
        self.sectionX_btn.clicked.connect(self.toggle_section_plane_x)
        ctrl_layout.addWidget(self.sectionX_btn)

        # Display mode radio buttons (Both / Y only / X only)
        ctrl_layout.addWidget(QtWidgets.QLabel("Display Mode"))
        self.rb_group = QtWidgets.QButtonGroup(self)
        self.rb_both = QtWidgets.QRadioButton("Both")
        self.rb_yonly = QtWidgets.QRadioButton("Y only")
        self.rb_xonly = QtWidgets.QRadioButton("X only")
        self.rb_both.setChecked(True)
        self.rb_group.addButton(self.rb_both)
        self.rb_group.addButton(self.rb_yonly)
        self.rb_group.addButton(self.rb_xonly)
        self.rb_both.toggled.connect(self.display_mode_changed)
        self.rb_yonly.toggled.connect(self.display_mode_changed)
        self.rb_xonly.toggled.connect(self.display_mode_changed)
        ctrl_layout.addWidget(self.rb_both)
        ctrl_layout.addWidget(self.rb_yonly)
        ctrl_layout.addWidget(self.rb_xonly)

        # Start / Stop button and status
        self.start_btn = QtWidgets.QPushButton("Start")
        self.start_btn.clicked.connect(self.start_stop)
        ctrl_layout.addWidget(self.start_btn)
        self.status_label = QtWidgets.QLabel("Stopped")
        self.status_label.setStyleSheet("color: red;")
        ctrl_layout.addWidget(self.status_label)

        # Stretch filler
        ctrl_layout.addStretch(1)

        # internal flags
        self.show_section_plane_y = False
        self.show_section_plane_x = False
        self.display_mode = 'Both'

        # 动态抽样/帧率控制参数
        self.run_stride = 3
        self.stop_stride = 1
        self.cur_stride = self.stop_stride
        self.max_stride = 8
        self.min_stride = 1
        self.target_fps = 30.0
        self.frame_budget = 1.0 / self.target_fps
        self._ema_frame_dt = self.frame_budget
        self._smooth_ok = 0
        self.slider_update_interval = 6
        self._since_slider = 0
        self._last_display_mode = self.display_mode
        self._ones_x = np.ones_like(self.x)
        self._ones_y = np.ones_like(self.y)

        # set initial slider numerical displays
        self.update_slider_labels()

        # connect figure resize to re-render so surfaces align
        self.canvas.mpl_connect('button_release_event', lambda e: self.render_frame())

    # --------- optimized numeric ---------
    def compute_wave_field_fast(self, t):
        Ns = int(self.NumSources)
        rho = self.rho_all[..., :Ns]
        jj = self.jj_all[..., :Ns]
        np.multiply(self.Diffphase, jj, out=self.tmp_arg[..., :Ns])
        self.tmp_arg[..., :Ns] += (self.Omega * t - self.K * rho)
        np.cos(self.tmp_arg[..., :Ns], out=self.tmp_Z3[..., :Ns])
        np.divide(self.A * self.tmp_Z3[..., :Ns], rho, out=self.tmp_Z3[..., :Ns])
        np.sum(self.tmp_Z3[..., :Ns], axis=2, out=self.Z_full)
        np.clip(self.Z_full, -self.ZCap, self.ZCap, out=self.Z_full)
        return self.Z_full

    def get_view_arrays(self, Z):
        s = self.cur_stride
        if s == 1:
            return self.X, self.Y, Z
        return self.X[::s, ::s], self.Y[::s, ::s], Z[::s, ::s]

    def adjust_stride(self, frame_dt):
        self._ema_frame_dt = 0.9 * self._ema_frame_dt + 0.1 * float(frame_dt)
        if self._ema_frame_dt > 1.2 * self.frame_budget and self.cur_stride < self.max_stride:
            self.cur_stride += 1
            self._smooth_ok = 0
            return
        if self._ema_frame_dt < 0.7 * self.frame_budget and self.cur_stride > self.min_stride:
            self._smooth_ok += 1
            if self._smooth_ok >= 12:
                self.cur_stride -= 1
                self._smooth_ok = 0
        else:
            self._smooth_ok = 0

    def add_slider(self, parent_layout, label_text, value, vmin, vmax, callback):
        lab = QtWidgets.QLabel(label_text)
        parent_layout.addWidget(lab)
        slider = QtWidgets.QSlider(Qt.Horizontal)
        slider.setMinimum(0)
        slider.setMaximum(1000)
        # store mapping parameters on slider
        slider._vmin = vmin
        slider._vmax = vmax
        slider.setValue(int(1000 * (value - vmin) / (vmax - vmin)))
        slider.valueChanged.connect(lambda v, s=slider, cb=callback: cb(self.slider_to_value(s, v)))
        parent_layout.addWidget(slider)
        value_label = QtWidgets.QLabel(f"{value:.4g}")
        parent_layout.addWidget(value_label)
        return slider, value_label

    @staticmethod
    def slider_to_value(slider, slider_pos):
        vmin = slider._vmin
        vmax = slider._vmax
        return vmin + (vmax - vmin) * (slider_pos / 1000.0)

    def update_slider_labels(self):
        self.omega_label.setText(f"{self.Omega:.4g}")
        self.k_label.setText(f"{self.K:.4g}")
        self.A_label.setText(f"{self.A:.4g}")
        self.phase_label.setText(f"{self.Diffphase:.4g}")
        self.t_label.setText(f"{self.curTime:.4g}")
        self.zcap_label.setText(f"{self.ZCap:.4g}")

    # ---------------- control callbacks ----------------
    def omega_changed(self, val):
        self.Omega = float(val)
        self.omega_label.setText(f"{self.Omega:.4g}")
        if not self.running:
            self.render_frame()

    def k_changed(self, val):
        self.K = float(val)
        self.k_label.setText(f"{self.K:.4g}")
        if not self.running:
            self.render_frame()

    def A_changed(self, val):
        self.A = float(val)
        self.A_label.setText(f"{self.A:.4g}")
        # adjust zcap slider max
        maxz = 3 * self.A
        self.zcap_slider._vmax = maxz
        # Keep ZCap within new bounds
        if self.ZCap > maxz:
            self.ZCap = maxz
            # update slider position
            pos = int(1000 * (self.ZCap - self.zcap_slider._vmin) / (self.zcap_slider._vmax - self.zcap_slider._vmin))
            self.zcap_slider.setValue(max(0, min(1000, pos)))
            self.zcap_label.setText(f"{self.ZCap:.4g}")
            self.ax3d.set_zlim(-self.ZCap, self.ZCap)
        if not self.running:
            self.render_frame()

    def phase_changed(self, val):
        self.Diffphase = float(val)
        self.phase_label.setText(f"{self.Diffphase:.4g}")
        if not self.running:
            self.render_frame()

    def n_changed(self):
        try:
            val = int(self.n_edit.text())
            val = max(1, min(200, val))
        except Exception:
            val = self.NumSources
        self.NumSources = val
        self.n_edit.setText(str(val))
        # recompute rho/theta to new N
        self.rho, self.theta = self.precompute_rho_theta(self.X, self.Y, self.NumSources, self.Disofparticles)
        if not self.running:
            self.render_frame()

    def t_changed(self, val):
        self.curTime = float(val)
        self.t_label.setText(f"{self.curTime:.4g}")
        if not self.running:
            self.render_frame()

    def sectionx_changed(self, sliderpos):
        # map sliderpos (0..1000) to x range
        xval = self.xlimVal * 2 * (sliderpos / 1000.0) - self.xlimVal
        self.sectionx_text.setText(f"X = {xval:.2f} m")
        if not self.running:
            self.render_frame()

    def sectiony_changed(self, sliderpos):
        yval = self.ylimVal * 2 * (sliderpos / 1000.0) - self.ylimVal
        self.sectiony_text.setText(f"Y = {yval:.2f} m")
        if not self.running:
            self.render_frame()

    def zcap_changed(self, val):
        self.ZCap = float(val)
        self.zcap_label.setText(f"{self.ZCap:.4g}")
        self.ax3d.set_zlim(-self.ZCap, self.ZCap)
        if not self.running:
            self.render_frame()

    def toggle_section_plane_y(self):
        self.show_section_plane_y = self.sectionY_btn.isChecked()
        if self.show_section_plane_y:
            self.sectionY_btn.setText("Hide Y-Section Plane")
        else:
            self.sectionY_btn.setText("Show Y-Section Plane")
        if not self.running:
            self.render_frame()

    def toggle_section_plane_x(self):
        self.show_section_plane_x = self.sectionX_btn.isChecked()
        if self.show_section_plane_x:
            self.sectionX_btn.setText("Hide X-Section Plane")
        else:
            self.sectionX_btn.setText("Show X-Section Plane")
        if not self.running:
            self.render_frame()

    def display_mode_changed(self,*args):
        if self.rb_both.isChecked():
            self.display_mode = 'Both'
        elif self.rb_yonly.isChecked():
            self.display_mode = 'Y only'
        else:
            self.display_mode = 'X only'
        if not self.running:
            self.render_frame()

    def start_stop(self):
        if self.running:
            self.timer.stop()
            self.running = False
            self.start_btn.setText("Start")
            self.status_label.setText("Stopped")
            self.status_label.setStyleSheet("color: red;")
        else:
            # sync slider time value with curTime (if user moved) before start
            self.timer.start()
            self.running = True
            self.start_btn.setText("Stop")
            self.status_label.setText("Running")
            self.status_label.setStyleSheet("color: green;")

    def timer_step(self):
        self.curTime += self.dt
        if self.running:
            self._since_slider += 1
            if self._since_slider >= self.slider_update_interval:
                tmax = self.t_slider._vmax
                val_mod = self.curTime % tmax
                pos = int(1000 * (val_mod - self.t_slider._vmin) / (tmax - self.t_slider._vmin))
                pos = max(0, min(1000, pos))
                self.t_slider.blockSignals(True)
                self.t_slider.setValue(pos)
                self.t_slider.blockSignals(False)
                self.t_label.setText(f"{self.curTime:.4g}")
                self._since_slider = 0
            t0 = time.perf_counter()
            self.render_frame()
            self.adjust_stride(time.perf_counter() - t0)
        else:
            tmax = self.t_slider._vmax
            val_mod = self.curTime % tmax
            pos = int(1000 * (val_mod - self.t_slider._vmin) / (tmax - self.t_slider._vmin))
            pos = max(0, min(1000, pos))
            self.t_slider.blockSignals(True)
            self.t_slider.setValue(pos)
            self.t_slider.blockSignals(False)
            self.t_label.setText(f"{self.curTime:.4g}")
            self.render_frame()

    # ---------------- rendering ----------------
    def render_frame(self):
        # 计算 Z 并抽稀视图
        Z = self.compute_wave_field_fast(self.curTime)
        Xv, Yv, Zv = self.get_view_arrays(Z)

        # 替换 3D surface（mplot3d 不支持高效 in-place 改 Z）
        try:
            if self.surf_collection is not None:
                self.surf_collection.remove()
        except Exception:
            pass
        self.surf_collection = self.ax3d.plot_surface(Xv, Yv, Zv, cmap='viridis', edgecolor='none', antialiased=False)
        self.ax3d.set_title(f'Phased Array Wave Field (3D) t={self.curTime:.2f}s')
        self.ax3d.set_zlim(-self.ZCap, self.ZCap)

        # section positions
        sectionY_pos = (self.sectiony_slider.value() / 1000.0) * (2 * self.ylimVal) - self.ylimVal
        sectionX_pos = (self.sectionx_slider.value() / 1000.0) * (2 * self.xlimVal) - self.xlimVal

        # find nearest indices
        idxY = (np.abs(self.y - sectionY_pos)).argmin()
        idxX = (np.abs(self.x - sectionX_pos)).argmin()

        # row and column for sections
        if 0 <= idxY < Z.shape[0]:
            rowZ = Z[idxY, :]
        else:
            rowZ = np.zeros_like(self.x)
        if 0 <= idxX < Z.shape[1]:
            colZ = Z[:, idxX]
        else:
            colZ = np.zeros_like(self.y)

        # 更新 3D 截面线
        self.section_line_h.set_data(self.x, sectionY_pos * np.ones_like(self.x))
        self.section_line_h.set_3d_properties(rowZ)
        self.section_line_v.set_data(sectionX_pos * np.ones_like(self.y), self.y)
        self.section_line_v.set_3d_properties(colZ)

        # 截面平面：只在可见时更新位置/重建
        if self.show_section_plane_y:
            try:
                self.planeY.remove()
            except Exception:
                pass
            SY = np.full_like(self.sxY_base, np.float32(sectionY_pos))
            self.planeY = self.ax3d.plot_surface(self.sxY_base, SY, self.szY_base, alpha=0.18, edgecolor='none', color='red')
            self.planeY.set_visible(True)
        else:
            self.planeY.set_visible(False)

        if self.show_section_plane_x:
            try:
                self.planeX.remove()
            except Exception:
                pass
            SX = np.full_like(self.sxX_base, np.float32(sectionX_pos))
            self.planeX = self.ax3d.plot_surface(SX, self.syX_base, self.szX_base, alpha=0.18, edgecolor='none', color='blue')
            self.planeX.set_visible(True)
        else:
            self.planeX.set_visible(False)

        showH = (self.display_mode in ['Both', 'Y only'])  # 红线（Y截面）
        showV = (self.display_mode in ['Both', 'X only'])  # 蓝线（X截面）

        # 更新可见性
        self.lineHY.set_visible(showH)
        self.lineVX.set_visible(showV)

        # 更新数据
        if showH:
            self.lineHY.set_data(self.x, rowZ)
        else:
            self.lineHY.set_data([], [])

        if showV:
            self.lineVX.set_data(self.y, colZ)
        else:
            self.lineVX.set_data([], [])

        # 自动调整坐标范围（只基于可见曲线）
        visible_data = []
        if showH:
            visible_data.append(rowZ)
        if showV:
            visible_data.append(colZ)

        if visible_data:
            allZ = np.concatenate(visible_data)
            pad = 0.02 * (allZ.max() - allZ.min() + np.finfo(float).eps)
            self.ax2d.set_ylim(allZ.min() - pad, allZ.max() + pad)
        else:
            self.ax2d.set_ylim(-1, 1)
        # x 轴与标签仅在模式变化时更新
        if self._last_display_mode != self.display_mode:
            if showH and showV:
                self.ax2d.set_xlim(min(self.x[0], self.y[0]), max(self.x[-1], self.y[-1]))
                self.ax2d.set_xlabel('x / y (m)')
            elif showH:
                self.ax2d.set_xlim(self.x[0], self.x[-1])
                self.ax2d.set_xlabel('x (m)')
            else:
                self.ax2d.set_xlim(self.y[0], self.y[-1])
                self.ax2d.set_xlabel('y (m)')
            self._last_display_mode = self.display_mode
        if showH and showV:
            # adjust x-limits to encompass both axes ranges
            self.ax2d.set_xlim(min(self.x[0], self.y[0]), max(self.x[-1], self.y[-1]))
        elif showH:
            self.ax2d.set_xlim(self.x[0], self.x[-1])
        else:
            self.ax2d.set_xlim(self.y[0], self.y[-1])

        # autoscale y with padding
        allZ = np.array([])
        if showH:
            allZ = np.concatenate((allZ, rowZ))
        if showV:
            allZ = np.concatenate((allZ, colZ))
        if allZ.size == 0 or not np.isfinite(allZ).all() or np.allclose(allZ.max(), allZ.min()):
            pad = max(1, self.ZCap * 0.1)
            self.ax2d.set_ylim(-pad, pad)
        else:
            pad = 0.02 * (allZ.max() - allZ.min() + np.finfo(float).eps)
            self.ax2d.set_ylim(allZ.min() - pad, allZ.max() + pad)

        # small legend
        self.ax2d.legend()

        # Redraw canvas
        self.canvas.draw_idle()

    # ----------------- application close -----------------
    def closeEvent(self, event):
        try:
            if self.timer.isActive():
                self.timer.stop()
        except Exception:
            pass
        event.accept()


def main():
    app = QtWidgets.QApplication(sys.argv)
    window = WavePhasedArrayGUI()
    window.resize(1200, 800)
    window.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
