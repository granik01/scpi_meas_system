import tkinter as tk
from tkinter import ttk
from tkinter import PhotoImage 
import ttkbootstrap as tb
from ttkbootstrap.constants import *
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
import numpy as np
import pandas as pd
from datetime import datetime
import os,sys
from OSCManager import SDS1000CFL
from GeneratorManager import SDG800
import pyvisa
import time
from pathlib import Path

class MeasurementApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Измерительная система")
        self.root.geometry("1200x700")
    
        # Стиль ttkbootstrap
        self.style = tb.Style("darkly")
        
        # Создаем основную структуру
        self.create_widgets()
        
    def create_widgets(self):
        # Основной контейнер
        main_container = tk.Frame(self.root)
        main_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Левая панель (элементы управления)
        left_panel = tk.Frame(main_container)
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=False, padx=(0, 10))
        
        # Правая панель (график)
        right_panel = tk.Frame(main_container)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        # === Группа: Управление генератором ===
        gen_frame = tb.Labelframe(left_panel, text="Управление генератором", bootstyle=INFO)
        gen_frame.pack(fill=tk.X, pady=(0, 10), ipadx=5, ipady=5)
        
        # Поле: Амплитуда импульса
        self.create_labeled_entry(gen_frame, "Амплитуда имп., В:", "amplitude", "3")
        
        # Поле: Длительность импульса
        self.create_labeled_entry(gen_frame, "Длительность имп., с:", "duration", "0.0000006")

        # Поле: Смещение
        self.create_labeled_entry(gen_frame, "Смещение, В:", "offset", "0.0")
        # Инверсия
        self.create_labeled_toggle(gen_frame, "Инверсия:", "invt")
        
        # === Группа: Управление осциллографом ===
        osc_frame = tb.Labelframe(left_panel, text="Управление осциллографом", bootstyle=WARNING)
        osc_frame.pack(fill=tk.X, pady=(0, 10), ipadx=5, ipady=5)
        
        # Поля осциллографа
        self.create_labeled_entry(osc_frame, "Шаг сетки по времени, нс:", "time_step", "100")
        self.create_labeled_entry(osc_frame, "Сдвиг t, нс:", "time_shift", "600")
        self.create_labeled_entry(osc_frame, "Шаг сетки U (1канал),В:", "voltage_step1", "2.0")
        self.create_labeled_entry(osc_frame, "Шаг сетки U (2канал),В:", "voltage_step2", "2.0")
        self.create_labeled_entry(osc_frame, "Триггер, В:", "triger_level", "1.0")
        
        # === Поля для сохранения данных ===
        save_frame = tk.Frame(left_panel)
        save_frame.pack(fill=tk.X, pady=(0, 10))
        
        # Директория
        self.create_labeled_entry(save_frame, "Директория:", "directory", "./measurements")
        
        # Имя файла
        self.create_labeled_entry(save_frame, "Имя файла:", "filename", f"measurement_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
        
        # === Кнопка Измерение ===
        self.measure_btn = tb.Button(
            left_panel, 
            text="ИЗМЕРЕНИЕ", 
            command=self.on_measurement,
            bootstyle=SUCCESS,
            width=20
        )
        self.measure_btn.pack(pady=10)
        
        # Добавляем статус бар
        self.status_var = tk.StringVar()
        self.status_var.set("Готов к измерению")
        status_bar = tb.Label(left_panel, textvariable=self.status_var, bootstyle=SECONDARY)
        status_bar.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 0))
        
        # === Создание графика ===
        self.create_plot(right_panel)
        
    def create_labeled_entry(self, parent, label_text, var_name, default_value=""):
        """Создает метку и поле ввода"""
        frame = tk.Frame(parent)
        frame.pack(fill=tk.X, pady=2)
        
        label = tb.Label(frame, text=label_text, width=25, anchor="w")
        label.pack(side=tk.LEFT, padx=3)
        
        var = tk.StringVar(value=default_value)
        setattr(self, f"{var_name}_var", var)
        
        entry = tb.Entry(frame, textvariable=var, width=15)
        entry.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=3)

    def create_labeled_toggle(self, parent, label_text, var_name, default_value=False):
        """Создает метку и кнопку ВКЛ/ВЫКЛ"""

        frame = tk.Frame(parent)
        frame.pack(fill=tk.X, pady=2)

        label = tb.Label(frame, text=label_text, width=25, anchor="w")
        label.pack(side=tk.LEFT)

        var = tk.BooleanVar(value=default_value)
        setattr(self, f"{var_name}_var", var)

        button = tb.Checkbutton(
            frame,
            text="ВЫКЛ",
            variable=var,
            bootstyle="toolbutton"
        )
        button.pack(side=tk.RIGHT,fill=tk.X, expand=True, padx=3)

        def update_text(*args):
            button.config(text="ВКЛ" if var.get() else "ВЫКЛ")

        var.trace_add("write", update_text)
        update_text()

    def create_labeled_combo(self, parent, label_text, var_name, default_value=""):
        """Создает метку и поле ввода"""
        frame = tk.Frame(parent)
        frame.pack(fill=tk.X, pady=2)
        
        label = tb.Label(frame, text=label_text, width=25, anchor="w")
        label.pack(side=tk.LEFT, padx=3)
        
        var = tk.StringVar(value=default_value)
        setattr(self, f"{var_name}_var", var)
        
        entry = tb.Entry(frame, textvariable=var, width=15)
        entry.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=3)
        
    def create_plot(self, parent):
        """Создает область для графика matplotlib"""
        # Создаем фигуру matplotlib
        self.fig = Figure(figsize=(8, 6), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.ax.set_title("Осциллограмма сигналов")
        self.ax.set_xlabel("Время t, с")
        self.ax.set_ylabel("Напряжение t, В")
        self.ax.grid(True, linestyle='--', alpha=0.7)
        # Инициализируем пустой график
        self.line, = self.ax.plot([], [], 'b-', linewidth=2)
        
        # Создаем холст для встраивания в tkinter
        self.canvas = FigureCanvasTkAgg(self.fig, parent)
        self.canvas.draw()
        # Добавить панель инструментов
        toolbar = NavigationToolbar2Tk(self.canvas, parent)
        toolbar.update()
        toolbar.pack(side=tk.BOTTOM, fill=tk.X)  # панель инструментов снизу
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        
    def on_measurement(self):
        """Обработчик нажатия кнопки Измерение"""
        try:
            # Обновляем статус
            self.status_var.set("Выполняется измерение...")
            self.root.update()
            
            # Получаем значения из полей ввода
            params = self.get_parameters()
            
            
            # Имитация измерения (генерируем тестовые данные)
            data = self.simulate_measurement(params)
            # data = self.generate_measurement()

            
            # Обновляем график
            if len(data['time']):
                figure = self.update_plot(data,params)
                # Сохраняем данные
                self.save_measurement(data, params,figure,data['pic'])
            
            # Обновляем статус
            self.status_var.set(f"Измерение завершено: {datetime.now().strftime('%H:%M:%S')}")
            
        except Exception as e:
            self.status_var.set(f"Ошибка: {str(e)}")
    
    def get_parameters(self):
        """Получает все параметры из полей ввода"""
        params = {
            'amplitude': float(self.amplitude_var.get()),
            'duration': float(self.duration_var.get()),
            'invt': self.invt_var.get(),
            'offset': float(self.offset_var.get()),
            'time_step': float(self.time_step_var.get()),
            'time_shift': float(self.time_shift_var.get()),
            'voltage_step1': float(self.voltage_step1_var.get()),
            'voltage_step2': float(self.voltage_step2_var.get()),
            'directory': self.directory_var.get(),
            'filename': self.filename_var.get(),
            'triger_level': float(self.triger_level_var.get())
        }
        return params

   

    def generate_measurement(self):
        """Генерирует тестовые данные в формате реальных измерений"""
        print("Получение данных (тестовый режим)!")
        
        # Параметры генерации сигнала
        sample_count = 1000          # количество отсчётов
        t_start = 0.0                # начальное время, с
        t_end = 10.0                 # конечное время, с
        
        # Временная ось (используем атрибут sara, если он задан, иначе — равномерная сетка)
        time_value = np.linspace(t_start, t_end, sample_count)
        
        time_value = np.asarray(time_value, dtype=float)
        n = len(time_value)
        
        # Базовые сигналы
        # CH1 (clean_signal): чистый синус + небольшой шум
        freq1 = 50.0                 # Гц
        amp1 = 2.0                   # В
        offset1 = 0.0                # В
        clean_signal = (offset1
                        + amp1 * np.sin(2 * np.pi * freq1 * time_value)
                        + 0.02 * np.random.randn(n))
        
        # CH2 (signal): синус с другой частотой, шумом и выбросами
        freq2 = 50.0
        amp2 = 2.0
        offset2 = 0.1
        signal = (offset2
                  + amp2 * np.sin(2 * np.pi * freq2 * time_value + np.pi / 6)
                  + 0.05 * np.random.randn(n))
        
        # Добавим несколько импульсных выбросов в CH2 (имитация помех)
        n_spikes = 5
        spike_idx = np.random.choice(n, size=n_spikes, replace=False)
        signal[spike_idx] += np.random.uniform(0.5, 1.5, size=n_spikes) * \
                             np.random.choice([-1, 1], size=n_spikes)
        
        # "Отфильтрованные" данные — сглаженные версии (например, скользящее среднее)
        def moving_average(x, w=5):
            if w < 2:
                return x.copy()
            kernel = np.ones(w) / w
            return np.convolve(x, kernel, mode='same')
        
        volt_value1_filtered = moving_average(clean_signal, w=5)
        volt_value2_filtered = moving_average(signal, w=5)
        time_value_filtered = time_value.copy()
        
        # Тестовая "картинка" (BMP) — простой пустой массив
        bmp = self._generate_test_bmp() if hasattr(self, "_generate_test_bmp") else b""
        
        return {
            'time': time_value,
            'signal': signal,
            'clean_signal': clean_signal,
            'time_filtered': time_value_filtered,
            'signal_filtered': volt_value2_filtered,
            'clean_signal_filtered': volt_value1_filtered,
            'pic': bmp
        }


    def _generate_test_bmp(self):
        """Генерирует простую тестовую BMP-картинку (RGB, 100x100)"""
        width, height = 100, 100
        # Простой градиент в RGB
        img = np.zeros((height, width, 3), dtype=np.uint8)
        img[:, :, 0] = np.linspace(0, 255, width, dtype=np.uint8)[None, :]   # R
        img[:, :, 1] = np.linspace(0, 255, height, dtype=np.uint8)[:, None]  # G
        img[:, :, 2] = 128                                                    # B
        return img



    def simulate_measurement(self, params):
        trig_level = float(params['triger_level']) #В
        puls_width = float(params['duration']) #c
        puls_amp = float(params['amplitude']) #В
        offset = float(params['offset'])
        time_shift = int(params['time_shift']) #нс
        time_div = float(params['time_step']) #нс
        vdiv1 = float(params['voltage_step1']) #В
        vdiv2 = float(params['voltage_step2']) #В
        directory = params['directory'] 
        filename = params['filename']
        invt = params['invt']
        
        rm = pyvisa.ResourceManager('C:/WINDOWS/System32/nivisa64.dll')
        print(rm.list_resources())

        osc = SDS1000CFL(rm)
        osc_connection = osc.connect()
        if osc_connection: 
            print("Connection with the Oscilloscope is successfully set!")
            print(f'Oscilloscope ID is {osc.requestID()}')
            osc.reset()
            osc.setup_oscilloscope_sds1000(vdiv1=vdiv1, vdiv2=vdiv2, tdiv=time_div, level=trig_level, time_shift=time_shift, invt=invt)
            vdiv1,ofst1 = osc.getPLT_conditions(1)
            vdiv2,ofst2 = osc.getPLT_conditions(2)
            tdiv,sara = osc.getTIME_conditions()
            print(f'Oscilloscope was configured!')

        gen = SDG800(rm)        
        gen_connection = gen.connect()
        if gen_connection: 
            print("Connection with the Generator is successfully set!")
        gen.reset()
        
        if invt:
            gen.setSignal(t=puls_width,amp=puls_amp/2,offset=(puls_amp/4)-(puls_amp/2),invt=invt)
        else:
            gen.setSignal(t=puls_width,amp=puls_amp/2,offset=puls_amp/4,invt=invt)
        #time.sleep(1)  
        
        gen.turnOn()
        gen.trig()
        #time.sleep(1)
        gen.turnOff()
        gen.close()

        #while osc.oscilloscope.query('INR?') != '1': pass
        time.sleep(1)

        if osc_connection:
            print("Получение данных!")
            volt_value2 = osc.getWFdata(2,vdiv2,ofst2)
            volt_value1 = osc.getWFdata(1,vdiv1,ofst1)        
            time_value = osc.calcTIME_value(len(volt_value2),tdiv,sara)
            time.sleep(1)
            bmp = osc.getBMP()
            osc.close()
            time_value_filtered,volt_value1_filtered,volt_value2_filtered = osc.filter_data(time_value,volt_value1,volt_value2,time_shift,time_div,trig_level)
        else: 
            volt_value2 = None
            volt_value1 = None
            time_value = None
            volt_value2_filtered = None
            volt_value1_filtered = None
            time_value_filtered = None
            bmp = None
        

        return {
            'time': time_value,
            'signal': volt_value2,
            'clean_signal':volt_value1,
            'time_filtered':time_value_filtered,
            'signal_filtered':volt_value2_filtered,
            'clean_signal_filtered':volt_value1_filtered,
            'pic':bmp}
        
    
    def update_plot(self, data, params):
        
        """Обновляет график с новыми данными"""
        # Очищаем график
        self.ax.clear()
        
        # Обновляем данные
        #self.ax.plot(data['time_filtered'], data['signal_filtered'], color='green',markersize=2, label='CH2-T')
        #self.ax.plot(data['time_filtered'], data['clean_signal_filtered'], color='gold',markersize=2,label='CH1-T')
        self.ax.plot(data['time'], data['signal'], color='green',markersize=2, label='CH2-T')
        self.ax.plot(data['time'], data['clean_signal'], color='red',markersize=2,label='CH1-T')
        
        # Настраиваем график
        self.ax.set_title(f"Осциллограмма сигнала (Амплитуда: {params['amplitude']} В)")
        self.ax.set_xlabel("Время t, с")
        self.ax.set_ylabel("Напряжение U, В")
        self.ax.grid(True, linestyle='--', alpha=0.7)
        self.ax.legend()
        
        # Перерисовываем график
        self.fig.tight_layout()
        self.canvas.draw()
        return self.fig
    
    def save_measurement(self, data, params, figure=None, bmp=None):
        df_full = pd.DataFrame({'t': data["time"], 'u1': data["clean_signal"], 'u2': data["signal"]})
        df_cut = pd.DataFrame({'tf': data["time_filtered"], 'u1f': data["clean_signal_filtered"], 'u2f': data["signal_filtered"]})
        """Сохраняет данные измерения в файл"""
        # Создаем директорию, если её нет
        os.makedirs(params['directory'], exist_ok=True)
        
        # Полный путь к файлу
        params_filepath = os.path.join(params['directory'], f"{params['filename']}_params.csv")
        filepath = os.path.join(params['directory'], f"{params['filename']}.csv")
        filepath_cut = os.path.join(params['directory'], f"{params['filename']}_cut.csv")

        # Сохраняем данные
        with open(params_filepath, 'w') as f:
            # Записываем параметры
            f.write("# Параметры измерения\n")
            for key, value in params.items():
                if key not in ['directory', 'filename']:
                    f.write(f"# {key}: {value}\n")

        print(f"Данные сохранены в: {params_filepath}")

        df_full.to_csv(filepath, sep=',', index=False)
                
        print(f"Данные сохранены в: {filepath}")

        df_cut.to_csv(filepath_cut, sep=',', index=False)
                
        print(f"Обработанные данные сохранены в: {filepath_cut}")

        plot_filepath = os.path.join(params['directory'], f"{params['filename']}.png")
        if figure is not None:
            figure.savefig(plot_filepath)
        print(f"Данные сохранены в: {plot_filepath}")

        bmp_filepath = os.path.join(params['directory'], f"{params['filename']}.bmp")
        if bmp is not None:
            f = open(bmp_filepath,'wb')
            f.write(bmp)
            f.flush()
            f.close()
        print(f"Данные сохранены в: {bmp_filepath}")

def main():
    root = tb.Window(themename="darkly")
    if sys.platform == "win32":
        root.iconbitmap(Path(__file__).parent / 'osc.ico')
    else:
        icon = PhotoImage(file=Path(__file__).parent / 'osc-5.png')
        root.iconphoto(True, icon)
    # root.iconbitmap(Path(__file__).parent/'osc.ico')
    app = MeasurementApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
