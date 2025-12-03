import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import serial.tools.list_ports
import subprocess
import os
import threading
import time
import glob

# 设置工作目录为脚本所在的目录
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# 现在你的工作目录已经设置为脚本所在的目录


# 调试开关
#
# 日志调试开关
# 设置为False可以关闭所有[DBG]输出
#DEBUG_MODE = True
DEBUG_MODE = False
#
# file与pipe模式选择开关
# 执行模式选择 - True: 管道方式, False: 文件方式
USE_PIPE_MODE = True  # 可以修改这个变量来切换执行模式

class Proxmark3GUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Proxmark3 GUI")
        self.root.geometry("800x600")
        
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
        title_label = ttk.Label(top_frame, text="Proxmark3 GUI")
        title_label.pack(side=tk.LEFT)
        
        # 端口选择区域（右侧）
        port_frame = ttk.Frame(top_frame)
        port_frame.pack(side=tk.RIGHT)
        
        # 第一行：端口选择相关控件
        port_row1 = ttk.Frame(port_frame)
        port_row1.pack(fill=tk.X, pady=(0, 5))
        
        # 端口下拉框
        ttk.Label(port_row1, text="端口选择:").pack(side=tk.LEFT, padx=(0, 5))
        self.port_var = tk.StringVar()
        self.port_combo = ttk.Combobox(port_row1, textvariable=self.port_var, 
                                      width=30, state="readonly")
        self.port_combo.pack(side=tk.LEFT, padx=(0, 5))
        
        # 刷新按钮
        refresh_btn = ttk.Button(port_row1, text="端口刷新", command=self.refresh_ports)
        refresh_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        # 连接测试按钮
        test_btn = ttk.Button(port_row1, text="连接测试", command=self.test_connection)
        test_btn.pack(side=tk.LEFT)
        
        # 第二行：调试模式和日志模式选择相关控件
        port_row2 = ttk.Frame(port_frame)
        port_row2.pack(fill=tk.X)
        
        # 调试模式标签（左侧）
        ttk.Label(port_row2, text="调试模式:").pack(side=tk.LEFT, padx=(0, 5))
        
        # 调试模式下拉选择窗口
        self.debug_mode_var = tk.StringVar(value="管道模式")
        self.debug_mode_combo = ttk.Combobox(port_row2, textvariable=self.debug_mode_var, 
                                           values=["管道模式", "文件模式"], 
                                           state="readonly", width=15)
        self.debug_mode_combo.pack(side=tk.LEFT, padx=(0, 5))
        
        # 绑定调试模式选择事件
        self.debug_mode_combo.bind('<<ComboboxSelected>>', self.on_debug_mode_changed)
        
        # 日志模式标签（与调试模式对齐）
        ttk.Label(port_row2, text="日志模式:").pack(side=tk.LEFT, padx=(20, 5))
        
        # 日志模式下拉选择窗口
        self.log_mode_var = tk.StringVar(value="普通日志")
        self.log_mode_combo = ttk.Combobox(port_row2, textvariable=self.log_mode_var, 
                                         values=["普通日志", "详细日志"], 
                                         state="readonly", width=15)
        self.log_mode_combo.pack(side=tk.LEFT, padx=(0, 5))
        
        # 绑定日志模式选择事件
        self.log_mode_combo.bind('<<ComboboxSelected>>', self.on_log_mode_changed)
        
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
        clear_btn.pack(side=tk.LEFT)
    
    def on_debug_mode_changed(self, event):
        """调试模式选择改变事件处理"""
        global USE_PIPE_MODE
        selected_mode = self.debug_mode_var.get()
        
        if selected_mode == "管道模式":
            USE_PIPE_MODE = True
            self.log_output("已切换到管道模式")
        elif selected_mode == "文件模式":
            USE_PIPE_MODE = False
            self.log_output("已切换到文件模式")
        
        self.debug_log(f"USE_PIPE_MODE 设置为: {USE_PIPE_MODE}")
    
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
        # 根据模式选择执行方式
        if USE_PIPE_MODE:
            return self._execute_pm3_operation_pipe_mode(
                      operation_name=operation_name,
                      commands=commands,
            )
        else:
            if operation_name == "连接测试":
                input_filename="hw_version_input.txt"
                bat_filename="pm3_connect.bat"
                log_filename="pm3_connect_log.txt"
            else:
                input_filename="hw_version_input.txt"
                bat_filename="pm3_connect.bat"
                log_filename="pm3_connect_log.txt"
            
            return self._execute_pm3_operation_file_mode(
                      operation_name=operation_name,
                      commands=commands,
                      input_filename=input_filename,
                      bat_filename=bat_filename,
                      log_filename=log_filename,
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
        if operation_name == "连接测试":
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
        else:
            self.debug_log(f"开始{operation_name}，选择的端口: {port_name}")
            # [container]
            client_dir = "client"
        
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
        bat_filename="pm3_pipe.bat"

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
                text=True,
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
        try:
            while True:
                line = process.stdout.readline()
                if not line:  # 进程结束
                    self.debug_log(f"bat process end!")
                    break
                if line.strip():
                    self.root.after(0, lambda line=line: self.log_output(line.rstrip()))
            
            # 等待进程结束
            return_code = process.wait()
            self.root.after(0, lambda: self.debug_log(f"{operation_name}完成，退出码: {return_code}"))

            if operation_name == "连接测试":
                self.root.after(0, lambda: self.debug_log(f"{operation_name}完成"))
                self.root.after(0, lambda: self.log_output(f"会话结束"))
            
        except Exception as e:
            self.root.after(0, lambda: self.log_output(f"读取输出错误: {str(e)}"))
    
    # execute pm3 in file mode:
    def _execute_pm3_operation_file_mode(self, operation_name, commands, input_filename, bat_filename, log_filename):
        """
        通用函数：执行PM3操作
        
        参数:
        operation_name: 操作名称（用于日志显示）
        commands: 要执行的命令列表
        input_filename: 输入文件名
        bat_filename: 批处理文件名
        log_filename: 日志文件名
        """
        # 0. 清理旧的临时文件
        self.debug_log("开始清理旧的临时文件...")
        cleaned_count = self.cleanup_old_files(input_filename, bat_filename, log_filename)
        if cleaned_count > 0:
            self.debug_log(f"清理完成，共删除 {cleaned_count} 个旧文件")
        
        check_result = {}
        check_pass = self._execute_pm3_condition_check(operation_name, check_result)
        if not check_pass:
            return False
        
        port_name = check_result['port']
        client_dir = check_result['client_path']
        
        # 3. 生成输入命令文件
        input_file = os.path.join(client_dir, input_filename)
        try:
            with open(input_file, 'w', encoding='utf-8') as f:
                for command in commands:
                    f.write(command + '\n')
            self.debug_log(f"已生成 {input_file}")
        except Exception as e:
            messagebox.showerror("错误", f"生成{input_filename}文件失败: {str(e)}")
            return False
        
        # 4. 生成批处理文件 - 保留原有的文件重定向机制
        bat_content = f'''@echo off
cd "%~dp0{client_dir}"
call setup.bat
proxmark3 {port_name} 1> {log_filename} 2>&1 < {input_filename}
'''
        
        try:
            with open(bat_filename, 'w', encoding='utf-8') as f:
                f.write(bat_content)
            self.debug_log(f"已生成 {bat_filename}")
        except Exception as e:
            messagebox.showerror("错误", f"生成批处理文件失败: {str(e)}")
            return False
        
        # 5. 在新线程中运行批处理文件
        threading.Thread(
            target=self._run_pm3_operation, 
            args=(bat_filename, client_dir, log_filename, operation_name),
            daemon=True
        ).start()
        return True
    
    def _run_pm3_operation(self, bat_file, client_dir, log_filename, operation_name):
        """在新线程中运行PM3操作，保留原有机制并增加实时显示"""
        try:
            self.debug_log(f"开始执行{operation_name}...")
            
            # 运行批处理文件
            process = subprocess.Popen(bat_file, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            
            # 启动实时日志读取线程
            log_file = os.path.join(client_dir, log_filename)
            stop_event = threading.Event()
            log_thread = threading.Thread(
                target=self._read_log_realtime, 
                args=(log_file, stop_event, operation_name),
                daemon=True
            )
            log_thread.start()
            
            # 添加完整的返回值检查机制
            exit_code = None
            try:
                exit_code = process.wait(timeout=300)
                stop_event.set()  # 停止日志读取线程
                
                if exit_code == 0:
                    self.debug_log(f"{operation_name}执行成功 (退出码: 0)")
                elif exit_code is not None:
                    error_mapping = {
                        1: "一般性错误",
                        2: "命令语法错误", 
                        9009: "程序未找到或路径错误",
                    }
                    error_msg = error_mapping.get(exit_code, f"未知错误代码: {exit_code}")
                    self.log_output(f"{operation_name}执行失败 - {error_msg} (退出码: {exit_code})")
                
            except subprocess.TimeoutExpired:
                process.kill()
                exit_code = -1
                stop_event.set()  # 停止日志读取线程
                self.log_output(f"错误: {operation_name}超时(300秒)，已终止进程")
                    
            # 等待日志读取线程结束
            log_thread.join(timeout=60)
            
            if operation_name == "连接测试":
                self.log_output(f"{operation_name}完成")
            else:
                self.debug_log(f"{operation_name}完成")
            
            # 保留原有的完整文件读取机制，确保显示所有内容
            # self._read_full_log_file(log_file, operation_name, exit_code)
                
        except Exception as e:
            error_msg = f"{operation_name}执行过程中出现异常: {str(e)}"
            self.root.after(0, lambda: self.log_output(error_msg))
    
    def _read_log_realtime(self, log_file, stop_event, operation_name):
        """实时读取日志文件，逐行显示"""
        # 等待日志文件创建
        max_wait_time = 10  # 最大等待时间（秒）
        wait_interval = 0.1  # 检查间隔（秒）
        waited_time = 0
        
        while not os.path.exists(log_file) and waited_time < max_wait_time:
            time.sleep(wait_interval)
            waited_time += wait_interval
        
        if not os.path.exists(log_file):
            self.root.after(0, lambda: self.log_output(f"错误: 日志文件未创建 {log_file}"))
            return
        
        # 记录已读取的位置
        last_position = 0
        
        while not stop_event.is_set():
            try:
                with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                    # 移动到上次读取的位置
                    f.seek(last_position)
                    
                    # 读取新内容
                    lines = f.readlines()
                    if lines:
                        # 更新位置
                        last_position = f.tell()
                        
                        # 显示新内容
                        for line in lines:
                            if line.strip():  # 忽略空行
                                # 在主线程中更新UI
                                self.root.after(0, lambda line=line: self.log_output(line.rstrip()))
            
            except Exception as e:
                self.debug_log(f"读取日志文件错误: {str(e)}")
            
            # 短暂休眠后继续检查
            time.sleep(0.5)  # 每0.5秒检查一次新内容
        
        # 在停止前再读取一次，确保获取所有内容
        try:
            with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                f.seek(last_position)
                lines = f.readlines()
                if lines:
                    for line in lines:
                        if line.strip():
                            self.root.after(0, lambda line=line: self.log_output(line.rstrip()))
        except Exception as e:
            self.debug_log(f"最终读取日志文件错误: {str(e)}")
    
    def _read_full_log_file(self, log_file, operation_name, exit_code):
        """保留原有的完整文件读取机制"""
        # 等待文件写入完成
        time.sleep(1)
        
        if os.path.exists(log_file):
            try:
                with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                    log_content = f.read()
                
                # 如果文件内容不为空，但实时显示可能已显示部分内容
                # 这里我们只显示操作结果，不重复显示内容
                self.root.after(0, lambda: self._display_operation_result(
                    log_content, exit_code, operation_name
                ))
            except Exception as e:
                self.root.after(0, lambda: self.log_output(f"读取完整日志文件失败: {str(e)}"))
        else:
            self.root.after(0, lambda: self.log_output(f"错误: 未找到日志文件{log_file}"))
    
    def _display_operation_result(self, content, exit_code, operation_name):
        """显示操作执行结果 - 保留原有逻辑"""
        self.debug_log("="*50)
        
        if exit_code == 0:
            self.debug_log(f"{operation_name}成功完成")
        elif exit_code == -1:
            self.log_output(f"{operation_name}超时")
        else:
            self.log_output(f"{operation_name}失败 (退出码: {exit_code})")
            
        self.debug_log("="*50)
        
        # 如果实时显示已经显示了内容，这里不再重复显示
        # 只显示操作结果信息
        if content.strip():
            # 检查是否已经显示了内容
            current_text = self.output_text.get(1.0, tk.END)
            if content not in current_text:
                self.log_output(content)
        else:
            self.log_output("日志文件为空，可能proxmark3未能正常输出")
            
        # 根据退出码显示不同的结束信息
        self.debug_log("="*50)
        if exit_code == 0:
            self.debug_log(f"{operation_name}成功！")
        elif exit_code == -1:
            self.log_output(f"{operation_name}超时，请检查设备连接")
        else:
            self.log_output(f"{operation_name}失败，请检查设备和配置")
        self.debug_log("="*50)
    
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

        for cmd in commands:
            self.bat_process.stdin.write(cmd + '\n')
        self.bat_process.stdin.flush()

        self.send_var.set("")  # 清空输入框

    def clear_output(self):
        """清空输出窗口并删除所有生成的临时文件"""
        # 清空文本显示区域
        self.output_text.delete(1.0, tk.END)
        
        # 删除所有生成的临时文件
        if USE_PIPE_MODE:
            files_to_delete = [
                # 当前目录的批处理文件
                "pm3_pipe.bat"
            ]
        else:
            files_to_delete = [
                # 当前目录的批处理文件
                "pm3_connect.bat",
                "pm3_general.bat",
                # client目录的输入和日志文件
                "client/hw_version_input.txt",
                "client/general_input.txt",
                "client/pm3_connect_log.txt",
                "client/pm3_general_log.txt"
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
    
    def log_output(self, message):
        """在输出窗口中添加日志信息"""
        #timestamp = time.strftime("%H:%M:%S")
        self.output_text.insert(tk.END, f"{message}\n")
        self.output_text.see(tk.END)
        self.output_text.update()

def main():
    root = tk.Tk()
    app = Proxmark3GUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()