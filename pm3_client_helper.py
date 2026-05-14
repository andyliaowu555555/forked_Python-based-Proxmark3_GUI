import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from pathlib import Path
from PIL import Image, ImageTk
import serial.tools.list_ports
import subprocess
import os
import threading
import time
import glob
import random

# test junwu commit

# 设置工作目录为脚本所在的目录
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# 现在你的工作目录已经设置为脚本所在的目录


# 调试开关
#
# 日志调试开关
# 设置为False可以关闭所有[DBG]输出
# DEBUG_MODE = True
DEBUG_MODE = False
#


class Proxmark3GUI:
    def __init__(self, root):
        # self.version = "V1.0 The Fallens"
        self.version = "V2.0 The Dark Lord"
        self.root = root
        self.root.title("Proxmark3 GUI: {0}".format(self.version))
        self.root.geometry("800x600+200+100")
        
        # 设置样式
        self.style = ttk.Style()
        self.style.configure('TButton', padding=5)
        self.style.configure('TCombobox', padding=5)
        
        self.setup_ui()
        self.refresh_ports()
        
    def setup_ui(self):
        # 顶部栏 - 标题和端口选择区域
        top_frame = ttk.Frame(self.root, padding="10")
        top_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # 标题
        title_label = ttk.Label(top_frame, text="[加载版本图像]")
        title_label.pack(side=tk.LEFT)
        self.title_label = title_label
        
        # 端口选择区域（右侧）
        port_frame = ttk.Frame(top_frame)
        port_frame.pack(side=tk.RIGHT)
        self.port_frame = port_frame
        
        # 第一行：端口选择相关控件
        port_row1 = ttk.Frame(port_frame)
        port_row1.pack(fill=tk.X, pady=(0, 5))
        
        # 端口下拉框
        ttk.Label(port_row1, text="端口选择:").pack(side=tk.LEFT, padx=(0, 5))
        self.port_var = tk.StringVar()
        self.port_combo = ttk.Combobox(port_row1, textvariable=self.port_var, 
                                      width=33, state="readonly")
        self.port_combo.pack(side=tk.LEFT, padx=(0, 5))
        
        # 刷新按钮
        refresh_btn = ttk.Button(port_row1, text="端口刷新", command=self.refresh_ports)
        refresh_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        # 第二行：日志模式和天线调制按钮
        port_row2 = ttk.Frame(port_frame)
        port_row2.pack(fill=tk.X, pady=(0, 5))

        ttk.Label(port_row2, text="日志模式:").pack(side=tk.LEFT, padx=(0, 5))

        # 日志模式下拉选择窗口
        self.log_mode_var = tk.StringVar(value="普通日志")
        self.log_mode_combo = ttk.Combobox(port_row2, textvariable=self.log_mode_var,
                                        values=["普通日志", "详细日志"],
                                        state="readonly", width=33)
        self.log_mode_combo.pack(side=tk.LEFT, padx=(0, 5))
        
        # 绑定日志模式选择事件
        self.log_mode_combo.bind('<<ComboboxSelected>>', self.on_log_mode_changed)
        
        # 连接测试按钮
        test_btn = ttk.Button(port_row2, text="连接测试", command=self.test_connection)
        test_btn.pack(side=tk.LEFT, padx=(0, 5))

        # 为连接测试按钮添加提示信息
        self.create_tooltip(test_btn,         "点击此按钮进行PM3连接测试\n"
                                              "关注: PM3UI LOGO是否出现")

        # 天线调制按钮
        self.antenna_btn = ttk.Button(port_row2, text="天线调制", command=self.antenna_tune)
        self.antenna_btn.pack(side=tk.LEFT)

        # 为天线调制按钮添加提示信息
        self.create_tooltip(self.antenna_btn, "此按钮显示天线信息\n"
                                              "天线调制仅显示是否调制好\n"
                                              "天线调制不会动态调制天线\n"
                                              "关注: LF antenna is OK\n"
                                              "关注: HF antenna is OK")

        # port row3
        port_row3 = ttk.Frame(master=port_frame)
        port_row3.pack(fill=tk.X)
        ttk.Label(port_row3, text="破解模式:").pack(side=tk.LEFT, padx=(0, 5))
        self.hack_mode_var = tk.StringVar(value="自动匹配模式")
        self.hack_mode_combo = ttk.Combobox(port_row3, textvariable=self.hack_mode_var,
                                           values=["Mifare Classic",
                                                   "Fudan Fm11rf08s",
                                                   "自动匹配模式"],
                                           state="readonly", width=33)
        self.hack_mode_combo.pack(side=tk.LEFT, padx=(0, 5))

        self.cardid_btn = ttk.Button(port_row3, text="卡片识别", command=self.card_identify)
        self.cardid_btn.pack(side=tk.LEFT, padx=(0, 5))

        # 为卡片识别按钮添加提示信息
        self.create_tooltip(self.cardid_btn,  "此按钮显示卡片类别信息\n"
                                              "目前仅支持以下各类卡片:\n"
                                              "Fingerprint: Fudan FM11RF08S\n"
                                              "Fingerprint: Fudan FM11RF08\n"
                                              "Fingerprint: NXP MF1ICS5035\n"
                                              "MagicTag: Gen 2 / CUID")

        self.hack_btn = ttk.Button(port_row3, text="卡密获取", command=self.card_hack_key)
        self.hack_btn.pack(side=tk.LEFT)

        # 为卡密获取按钮添加提示信息
        self.create_tooltip(self.hack_btn,   "此按钮显示获取的卡密\n"
                                             "获取到卡密后需要用工具读取扇区数据\n"
                                             "推荐工具为: Mifare Classic Tool")

        # 加载版本特定图像
        self.setup_title_image()


        # 中间区域 - 原始命令显示窗口
        mid_frame = ttk.Frame(self.root, padding="10")
        mid_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        ttk.Label(mid_frame, text="原始命令窗口:").pack(anchor=tk.W)
        
        # 创建带滚动条的文本显示区域
        self.output_text = scrolledtext.ScrolledText(mid_frame, width=80, height=20, 
                                                   font=('Consolas', 10))
        self.output_text.pack(fill=tk.BOTH, expand=True, pady=(5, 0))
        
        # 底部区域 - 发送窗口
        bottom_frame = ttk.Frame(self.root, padding="10")
        bottom_frame.pack(fill=tk.X, padx=10, pady=5)
        
        ttk.Label(bottom_frame, text="发送窗口:", font=('Arial', 10, 'bold')).pack(anchor=tk.W)
        
        # 发送输入区域
        send_frame = ttk.Frame(bottom_frame)
        send_frame.pack(fill=tk.X, pady=(5, 0))
        
        self.send_var = tk.StringVar()
        self.send_entry = ttk.Entry(send_frame, textvariable=self.send_var, width=60)
        self.send_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        
        # 绑定回车键到发送命令
        self.send_entry.bind('<Return>', lambda event: self.send_command())
        
        # 发送按钮
        send_btn = ttk.Button(send_frame, text="发送", command=self.send_command)
        send_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        # 清空输出按钮
        clear_btn = ttk.Button(send_frame, text="清空输出", command=self.clear_output)
        clear_btn.pack(side=tk.LEFT, padx=(0, 5))

        # 密钥整理按钮
        key_organize_btn = ttk.Button(send_frame, text="密钥整理", command=self.key_organize)
        key_organize_btn.pack(side=tk.LEFT)

        # 为密钥整理按钮添加提示信息
        self.create_tooltip(key_organize_btn, "此按钮整理获取到的密钥\n"
                                              "请将以下文件之一粘贴到发送窗口:\n"
                                              "hf-mf-AABBCCDD-dump.bin\n"
                                              "hf-mf-AABBCCDD-dump.json")

        # 显示过滤列表
        self.filter_patterns = []

        # 一些需要记录的杂项
        self.bat_process = None
        self.bat_process_return_code = 0
        self.cmd_info_collect = False
        self.card_identify_list = [] # 存储卡片识别过程信息

    def setup_title_image(self):
        """加载版本特定图像"""
        # img_path = "images/the_fallens.gif"
        img_path = "images/the_dark_lord.gif"
        if os.path.exists(img_path):
            try:
                self.port_frame.update()
                port_frame_height = self.port_frame.winfo_height()
                # print("[DBG]port_frame_height:{0}".format(port_frame_height))
                ori_image = Image.open(img_path)
                ori_width, ori_height = ori_image.size
                aspect_ratio = ori_width / ori_height
                new_height = port_frame_height
                new_width = int(aspect_ratio * new_height)
                resized_image = ori_image.resize((new_width, new_height), Image.LANCZOS)
                self.visual_photo = ImageTk.PhotoImage(resized_image)
                self.title_label.configure(image=self.visual_photo)
            except Exception as e:
                self.title_label.configure(text="[图像加载失败]")
        else:
            self.title_label.configure(text="[版本图像缺失]")

    def read_mf_binary_simple(self, file_path_obj):
        """
            使用pathlib实现的MIFARE二进制文件读取函数
            Args:
                file_path_obj: 要读取的二进制文件路径对象
            Raises:
                FileNotFoundError: 文件不存在
                IOError: 文件读取错误
                RuntimeError: 其它未知错误
        """
        if not file_path_obj.exists():
            raise FileNotFoundError(f"No such file or directory:{file_path_obj}")
        try:
            with file_path_obj.open("rb") as file:
                block = 0
                key_block = 0
                skip_set = {7, 8, 9, 10}
                chunk_size = 16
                while True:
                    chunk = file.read(chunk_size)
                    if not chunk:
                        # print(f"total block:{block}, total key block:{key_block}")
                        self.log_output2(f"Total Blocks:{block}, Total Key Blocks:{key_block}")
                        break
                    else:
                        block += 1
                        if block % 4 == 0:
                            for index, byte in enumerate(chunk, start=1):
                                if index not in skip_set:
                                    # print(f"{byte:02X}", end="")
                                    self.log_output2(f"{byte:02X}", end="")
                                if index == 6:
                                    # print("")
                                    self.log_output2(f"", end="\n")
                            else:
                                # print("")
                                self.log_output2(f"", end="\n")
                                key_block += 1
        except IOError as e:
            raise IOError(f"read error:{e}")
        except Exception as e:
            raise RuntimeError(f"unknown error:{e}")

    def key_organize(self):
        """整理密钥, 方便MIFARE Classic Tool使用"""

        input_file = self.send_var.get().strip()
        if not input_file:
            messagebox.showwarning("警告", "请输入要整理的文件名称:\n"
                                           "例如: hf-mf-744450A6-dump.bin\n"
                                           "例如: hf-mf-744450A6-dump.json")
            return

        client_dir = Path.cwd() / "client"
        file_path_obj = client_dir / input_file
        # print(f"file_path_obj:{file_path_obj}, type:{type(file_path_obj)}")
        # print(f"file_path_obj.suffix:{file_path_obj.suffix}, type:{type(file_path_obj.suffix)}")

        file_suffix = file_path_obj.suffix
        if file_suffix != ".bin" and file_suffix != ".json":
            messagebox.showerror("错误", "后缀仅支持.bin或.json格式文件!")
            return

        if file_suffix == ".bin":
            try:
                self.read_mf_binary_simple(file_path_obj)
            except FileNotFoundError as e:
                print(f".bin error:{e}")
            except IOError as e:
                print(f".bin error:{e}")
            except RuntimeError as e:
                print(f".bin error:{e}")
        elif file_suffix == ".json":
            messagebox.showwarning("警告", "待后续支持json格式文件整理!")

        return

    def create_tooltip(self, widget, text):
        """创建工具提示"""
        def on_enter(event):
            tooltip = tk.Toplevel()
            tooltip.wm_overrideredirect(True)
            tooltip.wm_geometry(f"+{event.x_root+10}+{event.y_root+10}")
            label = ttk.Label(tooltip, text=text, background="yellow", relief="solid", borderwidth=1)
            label.pack()
            widget.tooltip = tooltip

        def on_leave(event):
            if hasattr(widget, 'tooltip'):
                widget.tooltip.destroy()
        widget.bind("<Enter>", on_enter)
        widget.bind("<Leave>", on_leave)

    def card_hack_key(self):
        """卡密获取功能"""
        hack_mode = self.hack_mode_var.get()
        self.log_output("破解模式:{0}".format(hack_mode))

        if hack_mode == "Mifare Classic":
            self.mifare_classic_recovery()
        elif hack_mode == "Fudan Fm11rf08s":
            self.fudan_fm11rf08s_recovery()
        elif hack_mode == "自动匹配模式":
            self.auto_match_recovery()

    def auto_match_recovery(self):
        """
        根据卡片型号与种类(Fingerprint or Magic Tag Information)
        自动匹配攻击方法
        必须先点击卡片识别以收集卡片信息
        Fudan FM11RF08S:
            fudan_fm11rf08s_recovery()
        其余:
            mifare_classic_recovery()
        """
        try:
            # print(f"len(self.card_identify_list)={len(self.card_identify_list)}")
            fingerprint_info_index = self.card_identify_list.index("[=] --- Fingerprint\n")+1
            fingerprint_info = self.card_identify_list[fingerprint_info_index]
            magictag_info_index = self.card_identify_list.index("[=] --- Magic Tag Information\n")+1
            magictag_info = self.card_identify_list[magictag_info_index]

        except Exception as e:
            messagebox.showerror(f"卡片识别错误", "请先进行卡片识别")
            self.log_output(f"获取Fingerprint或Magic Tag Information下标异常")
            result = False
        else:
            # self.log_output2(f"\n卡片指纹信息:{fingerprint_info}", end="")
            # self.log_output2(f"魔术卡片信息:{magictag_info}", end="")
            if "<n/a>" in fingerprint_info and "<n/a>" in magictag_info:
                messagebox.showerror(f"卡片识别错误", "未知卡片信息")
                self.log_output(f"卡片指纹信息与魔术卡片信息均为<n/a>")
                result = False
            else:
                if "Fudan FM11RF08S" in fingerprint_info:
                    self.log_output(f"卡片指纹信息:{fingerprint_info}"
                                    f"卡片魔术信息:{magictag_info}"
                                    f"破解模式: fudanfm11rf08s")
                    self.fudan_fm11rf08s_recovery()
                elif "Fudan FM11RF08" in fingerprint_info or\
                      "NXP MF11CS5035" in fingerprint_info or\
                      "Gen 2 / CUID" in magictag_info:
                    self.mifare_classic_recovery()
                result = True
        finally:
            if not result:
                return result

    def mifare_classic_recovery(self):
        """
        破解MIFARE CLASSIC系列卡片:
        --- Fingerprint
            Fudan FM11RF08
        --- Fingerprint
            NXP MF1ICS5035
        --- Magic Tag Information
            agic capabilities... Gen 2 / CUID
        """
        # 显示过滤列表
        filter_patterns = ["[+] found keys:"]
        self.enable_output_filter(filter_patterns, True, True)
        commands = ["hf mf autopwn"]
        for cmd in commands:
            self.bat_process.stdin.write(cmd + '\n')
        self.bat_process.stdin.flush()

    def fudan_fm11rf08s_recovery(self):
        """
        破解复旦微FM11RF08S系列卡片
        参考文档请见: https://eprint.iacr.org/2024/1275.pdf
        参考方法请见: https://github.com/kazutoiris/pm3-fudan
        """

        warning_msg = "FM11RF08S功能使用提示"
        result = None

        # 如果当前已经连接客户端, 需要先关闭连接
        if self.bat_process:
            filter_patterns = []
            self.enable_output_filter(filter_patterns, False)
            commands = ["quit"]
            for cmd in commands:
                self.bat_process.stdin.write(cmd + '\n')
            self.bat_process.stdin.flush()
            self.log_output(f"正在退出当前会话....")
            time.sleep(5)

        if self.bat_process_return_code != 0:
            messagebox.showerror(title=f"{warning_msg}:", message=f"当前连接未正常关闭, 请关闭当前连接后重试")
            return False

        # 检查client与fudan目录
        self.log_output(f"检查client与fudan目录...")
        client_dir = "client"
        fudan_dir = "fudan"

        # 为什么还要检查client目录: 因为该功能的执行不依赖连接, 防止忘记拷贝client
        if not os.path.exists(client_dir):
            messagebox.showerror(f"{warning_msg}:", f"当前目录下不存在 {client_dir} 目录\n该功能暂不可用")
            self.log_output(f"错误: 找不到 {client_dir} 目录")
            return False
        self.log_output(f"检查{client_dir}目录...(通过)")

        if not os.path.exists(fudan_dir):
            messagebox.showerror(f"{warning_msg}:", f"当前目录下不存在 {fudan_dir} 目录\n该功能暂不可用")
            self.log_output(f"错误: 找不到 {fudan_dir} 目录")
            return False
        self.log_output(f"检查{fudan_dir}目录...(通过)")

        selected_port = self.port_var.get()
        if not selected_port:
            messagebox.showerror(f"{warning_msg}:", "请先选择一个COM端口")
            return False

        port_name = self.get_port_name(selected_port)
        self.log_output(f"选择的COM端口为: {port_name}\n攻击开始:")
        try:
            # 使用Popen实现实时输出
            self.fudan_process = subprocess.Popen(
                # fm11rf08s_recovery.py同步修改: debug .py (for code debug)
                ["python", "./fudan/fm11rf08s_recovery.py", "--port", f"{port_name}"],
                # fm11rf08s_recovery.py同步修改: debug .exe (for release)
                # ["./fudan/fm11rf08s_recovery.exe", "--port", f"{port_name}"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True,
                bufsize=1 # PIPE采用行缓冲策略, 重定位到PIPE的子进程print要加flush=True
            )

            # 实时读取标准输出并加以过滤:
            # in client code ui.c:
            # ERR: [!!]
            # FAILED: [-]
            # DEBUG: [#]
            # HINT: [?]
            # SUCCESS: [+]
            # WARNING: [!]
            # INFO: [=]
            stdout_lines = []
            display_flags = []
            for line in self.fudan_process.stdout:
                # self.log_output2(".", end = "")
                # self.log_output2(f"{line}", end="")
                # display ERR/FAILED/SUCCESS/WARNING messages
                if line.startswith((f"[!!]", f"[-]", f"[+]", f"[!]")):
                    if len(display_flags) > 0 and display_flags[len(display_flags) - 1] == "-":
                        self.log_output2("", end="\n")
                    self.log_output2(f"{line}", end="")
                    display_flags.append("+") # "+" for available message
                else:
                    self.log_output2(f".", end="")
                    display_flags.append("-") # "-" for unavailable message
                stdout_lines.append(line)

            # 等待进程结束并获取剩余输出
            stderr = self.fudan_process.stderr.read()
            returncode = self.fudan_process.wait()
            stdout = ''.join(stdout_lines)

        except Exception as e:
            messagebox.showerror("f{warning_msg}:", "程序运行出现异常, 请检查日志并重试")
            self.log_output(f"\n程序运行出现异常: {str(e)}")
            result = False
        else:
            if returncode != 0:
                self.debug_log(f"\n进程退出出错, 返回码:{returncode}")
                result = False
            else:
                self.log_output(f"\n执行成功, 会话结束, 返回码:{returncode}")
                result = True
        finally:
            return result

    def card_identify(self):
        """
        卡片类别识别功能(注意同步修改self.cardid_btn注释说明)
           目前仅支持以下各类卡:
           --- Fingerprint
               Fudan FM11RF08S
           --- Fingerprint
               Fudan FM11RF08
           --- Fingerprint
               NXP MF1ICS5035
           --- Magic Tag Information
               Magic capabilities... Gen 2 / CUID
        """
        # 存储卡片识别过程中的信息
        self.card_identify_list.clear()
        # 显示过滤列表
        filter_patterns = ["[=] --- Fingerprint"]
        self.enable_output_filter(filter_patterns, True, card_hack_key_mode=True, cmd_info_collect=True)
        commands = ["hf mf info"]
        for cmd in commands:
            self.bat_process.stdin.write(cmd + '\n')
        self.bat_process.stdin.flush()

    def antenna_tune(self):
        """天线调制功能"""
        # 显示过滤列表
        filter_patterns = ["[=] -------- LF Antenna ----------",
                           "[+] LF antenna............ ok",
                           "[=] -------- HF Antenna ----------",
                           "[+] HF antenna ( ok )",
                          ]
        self.enable_output_filter(filter_patterns, True)
        commands = ["hw tune"]
        for cmd in commands:
            self.bat_process.stdin.write(cmd + '\n')
        self.bat_process.stdin.flush()
    
    def on_log_mode_changed(self, event):
        """日志模式选择改变事件处理"""
        global DEBUG_MODE
        selected_mode = self.log_mode_var.get()
        
        if selected_mode == "普通日志":
            DEBUG_MODE = False
            self.log_output("已切换到普通日志模式")
        elif selected_mode == "详细日志":
            DEBUG_MODE = True
            self.log_output("已切换到详细日志模式")
    
    def debug_log(self, message):
        """调试日志输出，受DEBUG_MODE控制"""
        if DEBUG_MODE:
            self.log_output(f"[DBG] {message}")
    
    def refresh_ports(self):
        """刷新COM端口列表"""
        ports = serial.tools.list_ports.comports()
        port_list = []
        
        for port, desc, hwid in sorted(ports):
            display_text = f"{desc}({port})"
            port_list.append(display_text)
        
        self.port_combo['values'] = port_list
        
        if port_list:
            self.port_combo.current(0)
        
        self.log_output(f"刷新端口列表，找到 {len(port_list)} 个端口")
    
    def get_port_name(self, display_text):
        """从显示文本中提取端口名（如COM16）"""
        if '(' in display_text and ')' in display_text:
            return display_text.split('(')[1].rstrip(')')
        return display_text
    
    def cleanup_old_files(self, input_filename, bat_filename, log_filename):
        """清理旧的临时文件"""
        client_dir = "client"
        files_to_cleanup = [
            # 当前目录的批处理文件
            bat_filename,
            # client目录的输入和日志文件
            os.path.join(client_dir, input_filename),
            os.path.join(client_dir, log_filename)
        ]
        
        cleaned_files = []
        for file_path in files_to_cleanup:
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
                    cleaned_files.append(file_path)
                    self.debug_log(f"已清理旧文件: {file_path}")
            except Exception as e:
                self.debug_log(f"清理文件失败 {file_path}: {str(e)}")
        
        if cleaned_files:
            self.debug_log(f"共清理了 {len(cleaned_files)} 个旧文件")
        
        return len(cleaned_files)
    
    # generic entry for pm3 operation functions
    def execute_pm3_operation_generic(self, operation_name, commands):
            return self._execute_pm3_operation_pipe_mode(
                operation_name=operation_name,
                commands=commands,
            )
    
    # condition check, return true or false
    # result_container contains the returned values
    def _execute_pm3_condition_check(self, operation_name, result_container):
        # 1. 检查端口选择
        selected_port = self.port_var.get()
        if not selected_port:
            messagebox.showerror("错误", "请先选择一个COM端口")
            return False
        
        # [container]
        port_name = self.get_port_name(selected_port)
        
        # 2. 检查client目录和文件
        self.log_output(f"开始{operation_name}，选择的端口: {port_name}")
        # [container]
        client_dir = "client"
        if not os.path.exists(client_dir):
            messagebox.showerror("错误", f"当前目录下不存在 {client_dir} 目录")
            self.log_output(f"错误: 找不到 {client_dir} 目录")
            return False
        
        required_files = ["setup.bat", "proxmark3.exe"]
        missing_files = []
        for file in required_files:
            file_path = os.path.join(client_dir, file)
            if not os.path.exists(file_path):
                missing_files.append(file)

        if missing_files:
            error_msg = f"client目录下缺少以下文件: {', '.join(missing_files)}"
            messagebox.showerror("错误", error_msg)
            self.log_output(f"错误: {error_msg}")
            return False

        self.log_output("目录和文件检查通过")

        result_container['port'] = port_name
        result_container['client_path'] = client_dir
        return True
    
    # execute pm3 in pipe mode:
    def _execute_pm3_operation_pipe_mode(self, operation_name, commands):
    
        check_result = {}
        check_pass = self._execute_pm3_condition_check(operation_name, check_result)
        if not check_pass:
            return False
        
        port_name = check_result['port']
        client_dir = check_result['client_path']
        
        # 3. 生成批处理文件
        bat_filename = "pm3_pipe.bat"

        if os.path.exists(bat_filename):
            os.remove(bat_filename)
        
        # Output will be flushed after every print
        bat_content = f'''@echo off
cd "%~dp0{client_dir}"
call setup.bat
proxmark3 --flush {port_name}
'''
        try:
            with open(bat_filename, 'w', encoding='utf-8') as f:
                f.write(bat_content)
            self.debug_log(f"已生成 {bat_filename}")
        except Exception as e:
            messagebox.showerror("错误", f"生成批处理文件失败: {str(e)}")
            return False
        
        """管道模式执行"""
        try:
            # 启动proxmark3进程
            process = subprocess.Popen(
                [bat_filename],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                #text=True,
                universal_newlines=True,
                bufsize=1
            )
            
            self.bat_process = process

            # 发送命令
            for command in commands:
                process.stdin.write(command + '\n')
            process.stdin.flush()
            
            # 在新线程中读取输出
            threading.Thread(
                target=self._read_pipe_output,
                args=(process, operation_name),
                daemon=True
            ).start()
            
            return True
            
        except Exception as e:
            self.log_output(f"管道模式执行失败: {str(e)}")
            return False

    def _read_pipe_output(self, process, operation_name):
        """读取管道输出"""
        # show banner and quotes
        self._show_banner_logo()
        self._show_banner_quotes()

        cmd_prefix = "[usb|script] pm3 -->"

        try:
            while True:
                line = process.stdout.readline()
                if not line:  # 进程结束
                    self.debug_log(f"bat process end!")
                    break
                if line.strip():
                    if self.cmd_info_collect:
                        self.card_identify_list.append(line)
                    if line.startswith(cmd_prefix):
                        #filter_patterns = self.filter_patterns
                        self.root.after(0, lambda line=line: self.log_output(line.rstrip()))
                    elif len(self.filter_patterns) > 0:
                        for pattern in self.filter_patterns:
                            if pattern in line:
                                self.root.after(0, lambda: self.log_output2("", end="\n"))
                                self.root.after(0, lambda line=line: self.log_output(line.rstrip()))
                                break
                        else:
                            self.root.after(0, lambda: self.log_output2(".", end=""))
                            continue

                        if self.card_hack_key_mode:
                            self.filter_patterns.clear()
                    else:
                        self.root.after(0, lambda line=line: self.log_output(line.rstrip()))
            
            # 等待进程结束
            return_code = process.wait()
            self.bat_process_return_code = return_code
            self.root.after(0, lambda: self.debug_log(f"{operation_name}完成，退出码: {return_code}"))

            if operation_name == "连接测试":
                self.root.after(0, lambda: self.debug_log(f"{operation_name}完成"))
                self.root.after(0, lambda: self.log_output(f"会话结束"))
            
        except Exception as e:
            self.root.after(0, lambda: self.log_output(f"读取输出错误: {str(e)}"))
    
    def test_connection(self):
        """连接测试功能"""
        # 使用通用函数执行连接测试
        commands = ["hw version"]
        self.execute_pm3_operation_generic(
            operation_name="连接测试",
            commands=commands,
        )
    
    def send_command(self):
        command = self.send_var.get().strip()
        if not command:
            messagebox.showwarning("警告", "请输入要发送的命令")
            return

        commands = [command]

        self.enable_output_filter([], False)

        for cmd in commands:
            self.bat_process.stdin.write(cmd + '\n')
        self.bat_process.stdin.flush()

        self.send_var.set("")  # 清空输入框

    def clear_output(self):
        """清空输出窗口并删除所有生成的临时文件"""
        # 清空文本显示区域
        self.output_text.delete(1.0, tk.END)
        
        # 删除所有生成的临时文件
        files_to_delete = [
            # 当前目录的批处理文件
            "pm3_pipe.bat"
        ]
        
        deleted_files = []
        for file_pattern in files_to_delete:
            # 使用glob处理可能的通配符
            for file_path in glob.glob(file_pattern):
                try:
                    if os.path.exists(file_path):
                        os.remove(file_path)
                        deleted_files.append(file_path)
                        self.debug_log(f"已删除文件: {file_path}")
                except Exception as e:
                    self.debug_log(f"删除文件失败 {file_path}: {str(e)}")
        
        if deleted_files:
            self.debug_log(f"已清空输出并删除 {len(deleted_files)} 个临时文件")
        else:
            self.debug_log("已清空输出，未找到临时文件")
    
    # we invent an output filter
    # so you can choose which to display and not
    def enable_output_filter(self, filter_patterns, enable, card_hack_key_mode=False, cmd_info_collect=False):

        self.filter_patterns.clear()

        if enable:
            self.filter_patterns = filter_patterns.copy()

        self.card_hack_key_mode = card_hack_key_mode

        # only designed for card_identify!
        self.cmd_info_collect = cmd_info_collect


    def log_output(self, message):
        """在输出窗口中添加日志信息"""
        #timestamp = time.strftime("%H:%M:%S")
        self.output_text.insert(tk.END, f"{message}\n")
        self.output_text.see(tk.END)
        self.output_text.update()

    def log_output2(self, message, end="\n"):
        """在输出窗口中添加日志信息"""
        # timestamp = time.strftime("%H:%M:%S")
        self.output_text.insert(tk.END, f"{message}{end}")
        self.output_text.see(tk.END)
        self.output_text.update()


    # show banner
    def _show_banner_logo(self):
        self.log_output("")
        self.log_output("  8888888b.  888b     d888  .d8888b.  888       888 888888888     ")
        self.log_output("  888   Y88b 8888b   d8888 d88P  Y88b 888       888    888        ")
        self.log_output("  888    888 88888b.d88888      .d88P 888       888    888        ")
        self.log_output("  888   d88P 888Y88888P888     8888\"  888       888    888       ")
        self.log_output("  8888888P\"  888 Y888P 888      \"Y8b. 888       888    888      ")
        self.log_output("  888        888  Y8P  888 888    88b 888       888    888        ")
        self.log_output("  888        888   \"   888 Y88b  d88P Y8b       d8Y    888       ")
        self.log_output("  888        888       888  \"Y8888P\"  \"Y888888888Y\"\"888888888")
        self.log_output("")

    # show quotes
    def _show_banner_quotes(self):
        quotes = (
            "  [Talk is cheap. Show me the code.]",
            "  [Microsoft isn't evil, they just make really crappy operating systems.]",
            "  [Intelligence is the ability to avoid doing work, yet getting the work done.]",
            "  [Release early, release often. And listen to your customers.]",
            "  [Don't reinvent the wheel.]",
            "  [Given enough eyeballs, all bugs are shallow.]",
            "  [Every good work of software starts by scratching a developer's personal itch.]",
            "  [There's more than one way to do it.]",
            "  [It's not a bug, it's a feature.]",
            "  [When in doubt, use brute force.]",
            "  [Standing on the shoulders of giants.]",
            "  [Works on my machine.]",
            "  [It was working yesterday.]",
            "  [If the implementation is hard to explain, it's a bad idea.]",
            "  [Beautiful is better than ugly.]",
        )
        self.log_output(random.choice(quotes))
        self.log_output("")

def main():
    root = tk.Tk()
    app = Proxmark3GUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()