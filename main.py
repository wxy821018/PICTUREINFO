#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
图片信息管理器
支持图片预览、EXIF信息查看、GPS位置查找、标记和元数据编辑
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from PIL import Image, ImageTk
import piexif
import json
import os
from datetime import datetime
import webbrowser
import math
import requests
import time
from urllib.parse import quote
import cv2
import numpy as np
try:
    from paddleocr import PaddleOCR
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False
    print("警告: PaddleOCR未安装，图像识别功能将不可用")

class PictureInfoManager:
    def __init__(self, root):
        self.root = root
        self.root.title("图片信息管理器")
        self.root.geometry("1400x800")  # 增加宽度以适应文件管理器面板
        self.root.minsize(1200, 600)  # 设置最小尺寸
        
        # 当前图片相关变量
        self.current_image_path = None
        self.current_image = None
        self.current_photo = None
        self.tags_data = {}  # 存储标签数据
        self.tags_file = "tags_data.json"
        
        # 初始化搜索状态变量
        self._search_completed = False
        self._search_start_time = None
        
        # 初始化图像识别状态变量
        self._recognition_completed = False
        self._recognition_start_time = None
        
        # 初始化OCR引擎
        self.ocr_engine = None
        if OCR_AVAILABLE:
            try:
                # 初始化PaddleOCR，使用中英文模型
                # 兼容不同版本的PaddleOCR参数
                try:
                    # 尝试新版本的参数
                    self.ocr_engine = PaddleOCR(use_textline_orientation=True, lang='ch')
                except TypeError:
                    try:
                        # 尝试旧版本的参数
                        self.ocr_engine = PaddleOCR(use_angle_cls=True, lang='ch')
                    except TypeError:
                        # 使用最基本的参数
                        self.ocr_engine = PaddleOCR(lang='ch')
                
                print("✅ OCR引擎初始化成功")
            except Exception as e:
                print(f"⚠️ OCR引擎初始化失败: {str(e)}")
                print("请尝试重新安装PaddleOCR: pip uninstall paddleocr && pip install paddleocr")
                self.ocr_engine = None
        
        # 初始化偏好设置
        self.search_range = tk.IntVar(value=200)  # 默认200米
        self.poi_restaurants = tk.BooleanVar(value=True)
        self.poi_attractions = tk.BooleanVar(value=True)
        self.poi_others = tk.BooleanVar(value=True)
        
        self.setup_ui()
        self.load_tags_data()
        self.load_preferences()
        
    def setup_ui(self):
        """设置用户界面"""
        # 主框架
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 顶部按钮区域
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=(0, 10))
        
        # 选择图片按钮
        ttk.Button(button_frame, text="选择图片", command=self.select_image).pack(side=tk.LEFT, padx=(0, 10))
        
        # 保存标记按钮
        ttk.Button(button_frame, text="保存标记", command=self.save_tags).pack(side=tk.LEFT, padx=(0, 10))
        
        # 在地图上查看按钮
        ttk.Button(button_frame, text="在地图上查看", command=self.view_on_map).pack(side=tk.LEFT, padx=(0, 10))
        
        # 主要内容区域 - 三列分割：文件管理器 | 图片预览 | 信息面板
        content_frame = ttk.Frame(main_frame)
        content_frame.pack(fill=tk.BOTH, expand=True)
        
        # 最左侧文件管理器区域
        file_manager_frame = ttk.LabelFrame(content_frame, text="📁 文件管理器")
        file_manager_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=False, padx=(0, 5))
        file_manager_frame.config(width=250)  # 固定宽度
        
        # 中间图片预览区域
        preview_frame = ttk.LabelFrame(content_frame, text="🖼️ 图片预览")
        preview_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))
        
        # 文件管理器内容
        self.setup_file_manager(file_manager_frame)
        
        # 图片显示标签
        self.image_label = ttk.Label(preview_frame, text="请选择一张图片")
        self.image_label.pack(expand=True)
        
        # 右侧信息区域
        right_frame = ttk.Frame(content_frame)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        # 创建notebook用于分页显示信息
        notebook = ttk.Notebook(right_frame)
        notebook.pack(fill=tk.BOTH, expand=True)
        
        # EXIF信息页面
        self.exif_frame = ttk.Frame(notebook)
        notebook.add(self.exif_frame, text="EXIF信息")
        
        # EXIF信息文本框
        self.exif_text = scrolledtext.ScrolledText(self.exif_frame, height=15, width=40)
        self.exif_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 标记页面
        self.tags_frame = ttk.Frame(notebook)
        notebook.add(self.tags_frame, text="标记和标签")
        
        # 标签输入区域
        ttk.Label(self.tags_frame, text="添加标签:").pack(anchor=tk.W, padx=5, pady=(5, 0))
        tag_input_frame = ttk.Frame(self.tags_frame)
        tag_input_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.tag_entry = ttk.Entry(tag_input_frame)
        self.tag_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        ttk.Button(tag_input_frame, text="添加", command=self.add_tag).pack(side=tk.RIGHT)
        
        # 当前标签显示
        ttk.Label(self.tags_frame, text="当前标签:").pack(anchor=tk.W, padx=5, pady=(10, 0))
        
        # 标签列表框
        self.tags_listbox = tk.Listbox(self.tags_frame, height=8)
        self.tags_listbox.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 删除标签按钮
        ttk.Button(self.tags_frame, text="删除选中标签", command=self.remove_tag).pack(pady=5)
        
        # 备注区域
        ttk.Label(self.tags_frame, text="备注:").pack(anchor=tk.W, padx=5, pady=(10, 0))
        self.notes_text = scrolledtext.ScrolledText(self.tags_frame, height=6, width=40)
        self.notes_text.pack(fill=tk.X, padx=5, pady=5)
        
        # GPS信息页面
        self.gps_frame = ttk.Frame(notebook)
        notebook.add(self.gps_frame, text="位置信息")
        
        # GPS信息显示
        self.gps_text = scrolledtext.ScrolledText(self.gps_frame, height=10, width=40)
        self.gps_text.pack(fill=tk.X, expand=False, padx=5, pady=5)
        
        # 位置查找按钮
        location_button_frame = ttk.Frame(self.gps_frame)
        location_button_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.find_location_button = ttk.Button(
            location_button_frame, 
            text="🔍 查找位置信息", 
            command=self.find_location_info
        )
        self.find_location_button.pack(side=tk.LEFT, padx=(0, 10))
        
        # 图像识别定位按钮
        self.image_recognition_button = ttk.Button(
            location_button_frame,
            text="🖼️ 图像识别定位",
            command=self.start_image_recognition
        )
        self.image_recognition_button.pack(side=tk.LEFT, padx=(0, 10))
        
        # 偏好设置区域
        preferences_frame = ttk.LabelFrame(self.gps_frame, text="🔧 搜索偏好设置")
        preferences_frame.pack(fill=tk.X, padx=5, pady=5)
        
        # 搜索范围设置
        range_frame = ttk.Frame(preferences_frame)
        range_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(range_frame, text="搜索范围:").pack(side=tk.LEFT)
        self.range_label = ttk.Label(range_frame, text="200米")
        self.range_label.pack(side=tk.LEFT, padx=(5, 10))
        
        self.range_scale = ttk.Scale(
            range_frame, 
            from_=200, 
            to=1000, 
            orient=tk.HORIZONTAL,
            variable=self.search_range,
            command=self.on_range_change
        )
        self.range_scale.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        
        ttk.Label(range_frame, text="1000米").pack(side=tk.RIGHT)
        
        # POI类型选择
        poi_frame = ttk.Frame(preferences_frame)
        poi_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(poi_frame, text="搜索类型:").pack(side=tk.LEFT)
        
        ttk.Checkbutton(
            poi_frame, 
            text="🍽️ 餐厅", 
            variable=self.poi_restaurants,
            command=self.save_preferences
        ).pack(side=tk.LEFT, padx=(10, 5))
        
        ttk.Checkbutton(
            poi_frame, 
            text="🎯 景点", 
            variable=self.poi_attractions,
            command=self.save_preferences
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Checkbutton(
            poi_frame, 
            text="🏢 其他", 
            variable=self.poi_others,
            command=self.save_preferences
        ).pack(side=tk.LEFT, padx=5)
        
        # 位置信息显示区域
        location_info_frame = ttk.LabelFrame(self.gps_frame, text="找到的位置")
        location_info_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 位置列表
        self.location_listbox = tk.Listbox(location_info_frame, height=12)
        self.location_listbox.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 位置操作按钮
        location_action_frame = ttk.Frame(location_info_frame)
        location_action_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Button(
            location_action_frame, 
            text="添加到标签", 
            command=self.add_location_to_tags
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(
            location_action_frame, 
            text="复制位置", 
            command=self.copy_location
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        # 添加写入EXIF按钮
        ttk.Button(
            location_action_frame, 
            text="写入EXIF", 
            command=self.write_location_to_exif
        ).pack(side=tk.LEFT)
        
    def on_range_change(self, value):
        """搜索范围滑动条改变时的回调"""
        range_value = int(float(value))
        if range_value < 1000:
            self.range_label.config(text=f"{range_value}米")
        else:
            self.range_label.config(text="1公里")
        self.save_preferences()
        
    def save_preferences(self):
        """保存偏好设置"""
        preferences = {
            'search_range': self.search_range.get(),
            'poi_restaurants': self.poi_restaurants.get(),
            'poi_attractions': self.poi_attractions.get(),
            'poi_others': self.poi_others.get()
        }
        
        try:
            with open('preferences.json', 'w', encoding='utf-8') as f:
                json.dump(preferences, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存偏好设置失败: {str(e)}")
            
    def load_preferences(self):
        """加载偏好设置"""
        try:
            with open('preferences.json', 'r', encoding='utf-8') as f:
                preferences = json.load(f)
                
            self.search_range.set(preferences.get('search_range', 200))
            self.poi_restaurants.set(preferences.get('poi_restaurants', True))
            self.poi_attractions.set(preferences.get('poi_attractions', True))
            self.poi_others.set(preferences.get('poi_others', True))
            
            # 更新范围标签显示
            range_value = self.search_range.get()
            if range_value < 1000:
                self.range_label.config(text=f"{range_value}米")
            else:
                self.range_label.config(text="1公里")
                
        except FileNotFoundError:
            # 文件不存在时使用默认设置
            pass
        except Exception as e:
            print(f"加载偏好设置失败: {str(e)}")
        
    def select_image(self):
        """选择图片文件"""
        file_path = filedialog.askopenfilename(
            title="选择图片文件",
            filetypes=[
                ("图片文件", "*.jpg *.jpeg *.png *.bmp *.gif *.tiff"),
                ("JPEG files", "*.jpg *.jpeg"),
                ("PNG files", "*.png"),
                ("所有文件", "*.*")
            ]
        )
        
        if file_path:
            self.current_image_path = file_path
            self.load_image()
            self.load_exif_data()
            self.load_image_tags()
            
    def load_image(self):
        """加载并显示图片"""
        if not self.current_image_path:
            return
            
        try:
            # 打开图片
            image = Image.open(self.current_image_path)
            self.current_image = image
            
            # 计算显示尺寸（保持比例，最大500x400）
            display_size = self.calculate_display_size(image.size, (500, 400))
            
            # 调整图片大小
            display_image = image.resize(display_size, Image.Resampling.LANCZOS)
            
            # 转换为tkinter可用的格式
            self.current_photo = ImageTk.PhotoImage(display_image)
            
            # 显示图片
            self.image_label.configure(image=self.current_photo, text="")
            
        except Exception as e:
            messagebox.showerror("错误", f"无法加载图片: {str(e)}")
            
    def calculate_display_size(self, original_size, max_size):
        """计算保持比例的显示尺寸"""
        orig_width, orig_height = original_size
        max_width, max_height = max_size
        
        # 计算缩放比例
        width_ratio = max_width / orig_width
        height_ratio = max_height / orig_height
        ratio = min(width_ratio, height_ratio)
        
        # 计算新尺寸
        new_width = int(orig_width * ratio)
        new_height = int(orig_height * ratio)
        
        return (new_width, new_height)
        
    def load_exif_data(self):
        """加载EXIF数据"""
        if not self.current_image_path:
            return
            
        try:
            # 清空之前的数据
            self.exif_text.delete(1.0, tk.END)
            self.gps_text.delete(1.0, tk.END)
            
            # 获取文件基本信息
            file_info = self.get_file_info()
            self.exif_text.insert(tk.END, "=== 文件信息 ===\n")
            self.exif_text.insert(tk.END, file_info)
            self.exif_text.insert(tk.END, "\n=== EXIF数据 ===\n")
            
            # 尝试读取EXIF数据
            exif_dict = piexif.load(self.current_image_path)
            
            # 处理各个EXIF段
            self.process_exif_section(exif_dict, "0th", "主要信息")
            self.process_exif_section(exif_dict, "Exif", "EXIF信息")
            self.process_exif_section(exif_dict, "GPS", "GPS信息")
            self.process_exif_section(exif_dict, "1st", "缩略图信息")
            
            # 单独处理GPS信息
            self.process_gps_data(exif_dict.get("GPS", {}))
            
        except Exception as e:
            self.exif_text.insert(tk.END, f"读取EXIF数据时出错: {str(e)}\n")
            
    def get_file_info(self):
        """获取文件基本信息"""
        try:
            stat = os.stat(self.current_image_path)
            size = stat.st_size
            
            # 格式化文件大小
            if size < 1024:
                size_str = f"{size} 字节"
            elif size < 1024 * 1024:
                size_str = f"{size / 1024:.1f} KB"
            else:
                size_str = f"{size / (1024 * 1024):.1f} MB"
                
            # 获取时间信息
            create_time = datetime.fromtimestamp(stat.st_ctime).strftime("%Y-%m-%d %H:%M:%S")
            modify_time = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            
            # 获取图片尺寸
            width, height = self.current_image.size
            
            info = f"文件路径: {self.current_image_path}\n"
            info += f"文件大小: {size_str}\n"
            info += f"图片尺寸: {width} x {height}\n"
            info += f"创建时间: {create_time}\n"
            info += f"修改时间: {modify_time}\n"
            
            return info
            
        except Exception as e:
            return f"获取文件信息失败: {str(e)}\n"
            
    def process_exif_section(self, exif_dict, section_name, display_name):
        """处理EXIF数据的某个段"""
        section_data = exif_dict.get(section_name, {})
        if not section_data:
            return
            
        self.exif_text.insert(tk.END, f"\n--- {display_name} ---\n")
        
        for tag_id, value in section_data.items():
            try:
                # 获取标签名称
                tag_name = piexif.TAGS[section_name].get(tag_id, {}).get("name", f"Unknown({tag_id})")
                
                # 格式化值
                if isinstance(value, bytes):
                    try:
                        value = value.decode('utf-8', errors='ignore')
                    except:
                        value = str(value)
                elif isinstance(value, tuple) and len(value) == 2:
                    # 分数格式
                    if value[1] != 0:
                        value = f"{value[0]}/{value[1]} ({value[0]/value[1]:.3f})"
                    else:
                        value = f"{value[0]}/{value[1]}"
                        
                self.exif_text.insert(tk.END, f"{tag_name}: {value}\n")
                
            except Exception as e:
                self.exif_text.insert(tk.END, f"Tag {tag_id}: 解析错误 - {str(e)}\n")
                
    def process_gps_data(self, gps_data):
        """处理GPS数据"""
        # 清空位置列表
        self.location_listbox.delete(0, tk.END)
        
        if not gps_data:
            self.gps_text.insert(tk.END, "此图片不包含GPS位置信息\n")
            self.find_location_button.config(state="disabled")
            
            # 提示可以使用图像识别功能
            self.location_listbox.insert(tk.END, "📍 此图片没有GPS位置信息")
            self.location_listbox.insert(tk.END, "")
            if self.ocr_engine:
                self.location_listbox.insert(tk.END, "🖼️ 可以尝试图像识别定位:")
                self.location_listbox.insert(tk.END, "• 识别图片中的文字信息")
                self.location_listbox.insert(tk.END, "• 识别店铺招牌、路标等")
                self.location_listbox.insert(tk.END, "• 根据文字线索搜索位置")
                self.location_listbox.insert(tk.END, "")
                self.location_listbox.insert(tk.END, "👆 点击 '🖼️ 图像识别定位' 开始")
                self.image_recognition_button.config(state="normal")
            else:
                self.location_listbox.insert(tk.END, "❌ 图像识别功能不可用")
                self.location_listbox.insert(tk.END, "需要安装: pip install paddleocr opencv-python")
                self.image_recognition_button.config(state="disabled")
            return
            
        self.gps_text.insert(tk.END, "=== GPS位置信息 ===\n\n")
        
        try:
            # 解析GPS坐标
            lat, lon = self.parse_gps_coordinates(gps_data)
            if lat is not None and lon is not None:
                self.gps_text.insert(tk.END, f"纬度: {lat:.6f}°\n")
                self.gps_text.insert(tk.END, f"经度: {lon:.6f}°\n")
                self.gps_text.insert(tk.END, f"坐标: {lat:.6f}, {lon:.6f}\n\n")
                
                # 保存坐标用于地图查看
                self.current_coordinates = (lat, lon)
                self.find_location_button.config(state="normal")
                
                # 自动查找位置信息
                self.root.after(1000, self.find_location_info)  # 延迟1秒自动查找
                
            else:
                self.gps_text.insert(tk.END, "无法解析GPS坐标\n\n")
                self.current_coordinates = None
                self.find_location_button.config(state="disabled")
                
        except Exception as e:
            self.gps_text.insert(tk.END, f"GPS数据解析错误: {str(e)}\n\n")
            self.current_coordinates = None
            self.find_location_button.config(state="disabled")
            
        # 显示原始GPS数据
        self.gps_text.insert(tk.END, "=== 原始GPS数据 ===\n")
        for tag_id, value in gps_data.items():
            try:
                tag_name = piexif.GPSIFD.get(tag_id, {}).get("name", f"Unknown({tag_id})")
                if isinstance(value, bytes):
                    value = value.decode('utf-8', errors='ignore')
                self.gps_text.insert(tk.END, f"{tag_name}: {value}\n")
            except:
                self.gps_text.insert(tk.END, f"Tag {tag_id}: {value}\n")
                
    def parse_gps_coordinates(self, gps_data):
        """解析GPS坐标"""
        try:
            # 获取纬度
            lat_ref = gps_data.get(piexif.GPSIFD.GPSLatitudeRef, b'N').decode()
            lat_dms = gps_data.get(piexif.GPSIFD.GPSLatitude)
            
            # 获取经度
            lon_ref = gps_data.get(piexif.GPSIFD.GPSLongitudeRef, b'E').decode()
            lon_dms = gps_data.get(piexif.GPSIFD.GPSLongitude)
            
            if not lat_dms or not lon_dms:
                return None, None
                
            # 转换DMS到十进制度数
            lat = self.dms_to_decimal(lat_dms)
            lon = self.dms_to_decimal(lon_dms)
            
            # 应用方向参考
            if lat_ref == 'S':
                lat = -lat
            if lon_ref == 'W':
                lon = -lon
                
            return lat, lon
            
        except Exception:
            return None, None
            
    def dms_to_decimal(self, dms):
        """将度分秒转换为十进制度数"""
        degrees = dms[0][0] / dms[0][1] if dms[0][1] != 0 else 0
        minutes = dms[1][0] / dms[1][1] if dms[1][1] != 0 else 0
        seconds = dms[2][0] / dms[2][1] if dms[2][1] != 0 else 0
        
        return degrees + minutes/60 + seconds/3600
        
    def view_on_map(self):
        """在地图上查看位置"""
        if not hasattr(self, 'current_coordinates') or not self.current_coordinates:
            messagebox.showwarning("警告", "当前图片没有GPS位置信息")
            return
            
        lat, lon = self.current_coordinates
        # 在Google Maps中打开
        url = f"https://www.google.com/maps?q={lat},{lon}"
        webbrowser.open(url)
        
    def load_tags_data(self):
        """加载标签数据"""
        try:
            if os.path.exists(self.tags_file):
                with open(self.tags_file, 'r', encoding='utf-8') as f:
                    self.tags_data = json.load(f)
            else:
                self.tags_data = {}
        except Exception as e:
            messagebox.showerror("错误", f"加载标签数据失败: {str(e)}")
            self.tags_data = {}
            
    def save_tags_data(self):
        """保存标签数据"""
        try:
            with open(self.tags_file, 'w', encoding='utf-8') as f:
                json.dump(self.tags_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            messagebox.showerror("错误", f"保存标签数据失败: {str(e)}")
            
    def load_image_tags(self):
        """加载当前图片的标签"""
        if not self.current_image_path:
            return
            
        # 清空列表和文本框
        self.tags_listbox.delete(0, tk.END)
        self.notes_text.delete(1.0, tk.END)
        
        # 获取当前图片的标签数据
        image_data = self.tags_data.get(self.current_image_path, {})
        
        # 加载标签
        tags = image_data.get('tags', [])
        for tag in tags:
            self.tags_listbox.insert(tk.END, tag)
            
        # 加载备注
        notes = image_data.get('notes', '')
        self.notes_text.insert(1.0, notes)
        
    def add_tag(self):
        """添加标签"""
        tag = self.tag_entry.get().strip()
        if not tag:
            return
            
        # 检查是否已存在
        current_tags = list(self.tags_listbox.get(0, tk.END))
        if tag not in current_tags:
            self.tags_listbox.insert(tk.END, tag)
            self.tag_entry.delete(0, tk.END)
        else:
            messagebox.showwarning("警告", "标签已存在")
            
    def remove_tag(self):
        """删除选中的标签"""
        selection = self.tags_listbox.curselection()
        if selection:
            self.tags_listbox.delete(selection[0])
            
    def save_tags(self):
        """保存当前图片的标签"""
        if not self.current_image_path:
            messagebox.showwarning("警告", "请先选择一张图片")
            return
            
        # 获取当前标签
        tags = list(self.tags_listbox.get(0, tk.END))
        notes = self.notes_text.get(1.0, tk.END).strip()
        
        # 保存到数据中
        self.tags_data[self.current_image_path] = {
            'tags': tags,
            'notes': notes,
            'timestamp': datetime.now().isoformat()
        }
        
        # 保存到文件
        self.save_tags_data()
        messagebox.showinfo("成功", "标签和备注已保存")
        
    def find_location_info(self):
        """查找GPS坐标的位置信息"""
        if not hasattr(self, 'current_coordinates') or not self.current_coordinates:
            messagebox.showwarning("警告", "当前图片没有GPS位置信息")
            return
            
        lat, lon = self.current_coordinates
        
        # 更新按钮状态
        self.find_location_button.config(text="🔍 查找中...", state="disabled")
        self.location_listbox.delete(0, tk.END)
        self.location_listbox.insert(tk.END, "正在查找位置信息...")
        self.location_listbox.insert(tk.END, "📡 连接地理服务...")
        
        # 设置超时恢复机制
        self._search_start_time = time.time()
        self.root.after(30000, self._check_search_timeout)  # 30秒超时检查
        
        # 在新线程中查找位置信息
        import threading
        thread = threading.Thread(target=self._search_location_thread, args=(lat, lon))
        thread.daemon = True
        thread.start()
        
    def _search_location_thread(self, lat, lon):
        """在后台线程中搜索位置信息"""
        try:
            # 添加进度提示
            self.root.after(0, self._update_search_progress, "🔍 搜索基础地址信息...")
            
            locations = self.reverse_geocode(lat, lon)
            
            # 标记搜索完成
            self._search_completed = True
            
            # 在主线程中更新UI
            self.root.after(0, self._update_location_results, locations)
            
        except Exception as e:
            self._search_completed = True
            self.root.after(0, self._update_location_results, [f"查找失败: {str(e)}"])
            
    def _update_search_progress(self, message):
        """更新搜索进度"""
        if hasattr(self, 'location_listbox') and self.location_listbox.size() > 0:
            # 更新最后一行的进度信息
            self.location_listbox.delete(self.location_listbox.size() - 1)
            self.location_listbox.insert(tk.END, message)
            
    def _check_search_timeout(self):
        """检查搜索是否超时"""
        if hasattr(self, '_search_completed') and self._search_completed:
            return  # 搜索已完成，不需要超时处理
            
        if hasattr(self, '_search_start_time'):
            elapsed = time.time() - self._search_start_time
            if elapsed >= 30:  # 30秒超时
                # 超时处理
                self.location_listbox.delete(0, tk.END)
                self.location_listbox.insert(tk.END, "⚠️ 搜索超时")
                self.location_listbox.insert(tk.END, "可能的原因:")
                self.location_listbox.insert(tk.END, "• 网络连接较慢")
                self.location_listbox.insert(tk.END, "• 服务器响应延迟")
                self.location_listbox.insert(tk.END, "• 位置较偏远，数据较少")
                self.location_listbox.insert(tk.END, "")
                self.location_listbox.insert(tk.END, "建议:")
                self.location_listbox.insert(tk.END, "• 检查网络连接")
                self.location_listbox.insert(tk.END, "• 稍后重试")
                self.location_listbox.insert(tk.END, "• 点击'查找位置信息'手动重试")
                
                # 恢复按钮状态
                self.find_location_button.config(text="🔍 查找位置信息", state="normal")
                self._search_completed = True
            
    def _update_location_results(self, locations):
        """更新位置搜索结果"""
        self.location_listbox.delete(0, tk.END)
        
        if not locations:
            self.location_listbox.insert(tk.END, "未找到位置信息")
            self.location_listbox.insert(tk.END, "")
            self.location_listbox.insert(tk.END, "可能的原因:")
            self.location_listbox.insert(tk.END, "• 图片没有GPS信息")
            self.location_listbox.insert(tk.END, "• 位置过于偏远")
            self.location_listbox.insert(tk.END, "• 网络连接问题")
        else:
            # 添加搜索成功提示
            self.location_listbox.insert(tk.END, f"✅ 搜索完成，找到 {len([l for l in locations if not l.startswith('===')])} 个位置")
            self.location_listbox.insert(tk.END, "")
            
            for location in locations:
                self.location_listbox.insert(tk.END, location)
                
        # 恢复按钮状态
        self.find_location_button.config(text="🔍 查找位置信息", state="normal")
        
    def reverse_geocode(self, lat, lon):
        """反向地理编码 - 根据坐标查找位置"""
        locations = []
        
        try:
            # 更新进度 - 搜索基础地址
            self.root.after(0, self._update_search_progress, "🔍 搜索基础地址信息...")
            
            # 使用OpenStreetMap Nominatim API
            base_url = "https://nominatim.openstreetmap.org/reverse"
            params = {
                'lat': lat,
                'lon': lon,
                'format': 'json',
                'addressdetails': 1,
                'extratags': 1,
                'namedetails': 1,
                'zoom': 18,  # 最详细的级别
                'accept-language': 'zh-CN,zh,en'
            }
            
            headers = {
                'User-Agent': 'PictureInfoManager/1.0'
            }
            
            response = requests.get(base_url, params=params, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                locations = self._parse_location_data(data)
            else:
                self.root.after(0, self._update_search_progress, f"⚠️ 基础地址搜索失败 (状态码: {response.status_code})")
                
            # 更新进度 - 搜索兴趣点
            self.root.after(0, self._update_search_progress, "🍽️ 搜索附近餐厅和景点...")
            
            # 添加额外的搜索 - 查找附近的兴趣点
            time.sleep(1)  # 避免频率限制
            poi_locations = self._search_nearby_places(lat, lon)
            locations.extend(poi_locations)
            
        except requests.Timeout:
            self.root.after(0, self._update_search_progress, "⚠️ 网络请求超时...")
            locations.append("网络请求超时，请检查网络连接")
        except requests.ConnectionError:
            self.root.after(0, self._update_search_progress, "⚠️ 网络连接失败...")
            locations.append("网络连接失败，请检查网络设置")
        except requests.RequestException as e:
            self.root.after(0, self._update_search_progress, f"⚠️ 网络请求失败: {str(e)}")
            locations.append(f"网络请求失败: {str(e)}")
        except Exception as e:
            self.root.after(0, self._update_search_progress, f"⚠️ 搜索失败: {str(e)}")
            locations.append(f"位置查找失败: {str(e)}")
            
        return locations
        
    def _parse_location_data(self, data):
        """解析位置数据"""
        locations = []
        
        if 'display_name' in data:
            # 主要地址
            locations.append(f"📍 {data['display_name']}")
            
        # 解析地址组件
        address = data.get('address', {})
        
        # 国家和省市
        country = address.get('country', '')
        state = address.get('state', '')
        city = address.get('city', address.get('town', address.get('village', '')))
        
        if country:
            locations.append(f"🌏 国家: {country}")
        if state:
            locations.append(f"🏛️ 省/州: {state}")
        if city:
            locations.append(f"🏙️ 城市: {city}")
            
        # 区域信息
        suburb = address.get('suburb', address.get('neighbourhood', ''))
        if suburb:
            locations.append(f"🏘️ 区域: {suburb}")
            
        # 道路信息
        road = address.get('road', address.get('street', ''))
        house_number = address.get('house_number', '')
        if road:
            road_info = f"🛣️ 街道: {road}"
            if house_number:
                road_info += f" {house_number}号"
            locations.append(road_info)
            
        # 建筑物和兴趣点
        building = address.get('building', '')
        amenity = address.get('amenity', '')
        shop = address.get('shop', '')
        tourism = address.get('tourism', '')
        
        if building:
            locations.append(f"🏢 建筑: {building}")
        if amenity:
            locations.append(f"🏪 设施: {amenity}")
        if shop:
            locations.append(f"🛍️ 商店: {shop}")
        if tourism:
            locations.append(f"🎯 景点: {tourism}")
            
        return locations
        
    def _search_nearby_places(self, lat, lon):
        """搜索附近的兴趣点（根据用户偏好设置）"""
        places = []
        search_count = 0
        
        try:
            # 获取用户搜索范围（米转换为度数）
            range_meters = self.search_range.get()
            
            # 根据用户选择的POI类型进行搜索
            if self.poi_restaurants.get():
                search_count += 1
                self.root.after(0, self._update_search_progress, f"🍽️ 搜索{range_meters}米内著名餐厅...")
                places.append("=== 🍽️ 附近著名餐厅 ===")
                restaurants = self._search_famous_restaurants(lat, lon, range_meters)
                places.extend(restaurants)
            
            if self.poi_attractions.get():
                search_count += 1
                self.root.after(0, self._update_search_progress, f"🎯 搜索{range_meters}米内著名景点...")
                places.append("=== 🎯 附近著名景点 ===")
                attractions = self._search_famous_attractions(lat, lon, range_meters)
                places.extend(attractions)
            
            if self.poi_others.get():
                search_count += 1
                self.root.after(0, self._update_search_progress, f"🏪 搜索{range_meters}米内其他兴趣点...")
                places.append("=== 🏪 其他兴趣点 ===")
                other_places = self._search_other_places(lat, lon, range_meters)
                places.extend(other_places)
            
            if search_count == 0:
                places.append("⚠️ 请至少选择一种POI类型进行搜索")
            else:
                # 完成搜索
                self.root.after(0, self._update_search_progress, f"✅ 搜索完成，找到 {search_count} 类地点...")
            
        except Exception as e:
            places.append(f"附近地点搜索失败: {str(e)}")
            
        return places
        
    def _search_famous_restaurants(self, lat, lon, range_meters=200):
        """搜索附近著名餐厅和美食"""
        restaurants = []
        
        try:
            search_url = "https://nominatim.openstreetmap.org/search"
            headers = {'User-Agent': 'PictureInfoManager/1.0'}
            
            # 根据用户设定的搜索范围动态调整
            # 1度约等于111公里，所以1米约等于0.000009度
            bbox_size = range_meters * 0.000009
            range_desc = f"{range_meters}米内"
            
            search_ranges = [(bbox_size, range_desc)]
            
            # 精简餐厅类型，只保留最重要的
            restaurant_types = [
                'restaurant', 'fast_food', 'cafe', 'bar'
            ]
            
            found_names = set()
            
            for bbox_size, range_desc in search_ranges:
                if len(restaurants) >= 8:  # 限制结果数量
                    break
                    
                bbox = f"{lon-bbox_size},{lat-bbox_size},{lon+bbox_size},{lat+bbox_size}"
                
                for amenity_type in restaurant_types:
                    if len(restaurants) >= 8:
                        break
                        
                    params = {
                        'format': 'json',
                        'amenity': amenity_type,
                        'limit': 5,
                        'bounded': 1,
                        'viewbox': bbox,
                        'accept-language': 'zh-CN,zh,en',
                        'addressdetails': 1,
                        'extratags': 1
                    }
                    
                    try:
                        response = requests.get(search_url, params=params, headers=headers, timeout=3)
                        if response.status_code == 200:
                            results = response.json()
                            
                            for result in results:
                                name = result.get('display_name', '').split(',')[0].strip()
                                if name and name not in found_names and len(name) > 2:
                                    # 获取餐厅类型
                                    amenity = result.get('extratags', {}).get('amenity', amenity_type)
                                    cuisine = result.get('extratags', {}).get('cuisine', '')
                                    
                                    # 格式化显示
                                    if cuisine:
                                        restaurant_info = f"🍽️ {name} ({self._translate_cuisine(cuisine)}) - {range_desc}"
                                    else:
                                        restaurant_info = f"🍽️ {name} ({self._translate_amenity(amenity)}) - {range_desc}"
                                    
                                    restaurants.append(restaurant_info)
                                    found_names.add(name)
                                    
                                    if len(restaurants) >= 8:
                                        break
                        
                        time.sleep(0.1)  # 减少延迟时间
                        
                    except:
                        continue
                        
        except Exception as e:
            restaurants.append(f"餐厅搜索失败: {str(e)}")
            
        return restaurants[:8]
        
    def _search_famous_attractions(self, lat, lon, range_meters=200):
        """搜索附近著名景点"""
        attractions = []
        
        try:
            search_url = "https://nominatim.openstreetmap.org/search"
            headers = {'User-Agent': 'PictureInfoManager/1.0'}
            
            # 根据用户设定的搜索范围动态调整
            bbox_size = range_meters * 0.000009
            range_desc = f"{range_meters}米内"
            
            search_ranges = [(bbox_size, range_desc)]
            
            # 精简景点类型，只保留最重要的
            attraction_types = [
                ('tourism', ['attraction', 'museum', 'viewpoint', 'monument']),
                ('amenity', ['theatre', 'cinema']),
                ('leisure', ['park', 'garden'])
            ]
            
            found_names = set()
            
            for bbox_size, range_desc in search_ranges:
                if len(attractions) >= 8:  # 限制结果数量
                    break
                    
                bbox = f"{lon-bbox_size},{lat-bbox_size},{lon+bbox_size},{lat+bbox_size}"
                
                for category, types in attraction_types:
                    if len(attractions) >= 8:
                        break
                        
                    for attr_type in types:
                        if len(attractions) >= 8:
                            break
                            
                        params = {
                            'format': 'json',
                            category: attr_type,
                            'limit': 3,
                            'bounded': 1,
                            'viewbox': bbox,
                            'accept-language': 'zh-CN,zh,en',
                            'addressdetails': 1,
                            'extratags': 1
                        }
                        
                        try:
                            response = requests.get(search_url, params=params, headers=headers, timeout=3)
                            if response.status_code == 200:
                                results = response.json()
                                
                                for result in results:
                                    name = result.get('display_name', '').split(',')[0].strip()
                                    if name and name not in found_names and len(name) > 2:
                                        # 获取景点类型
                                        attr_category = self._get_attraction_category(result, category, attr_type)
                                        
                                        attraction_info = f"🎯 {name} ({attr_category}) - {range_desc}"
                                        attractions.append(attraction_info)
                                        found_names.add(name)
                                        
                                        if len(attractions) >= 8:
                                            break
                            
                            time.sleep(0.1)  # 减少延迟时间
                            
                        except:
                            continue
                            
        except Exception as e:
            attractions.append(f"景点搜索失败: {str(e)}")
            
        return attractions[:8]
        
    def _search_other_places(self, lat, lon, range_meters=200):
        """搜索其他兴趣点"""
        places = []
        
        try:
            search_url = "https://nominatim.openstreetmap.org/search"
            headers = {'User-Agent': 'PictureInfoManager/1.0'}
            
            # 根据用户设定的搜索范围动态调整
            bbox_size = range_meters * 0.000009
            bbox = f"{lon-bbox_size},{lat-bbox_size},{lon+bbox_size},{lat+bbox_size}"
            
            # 精简其他兴趣点类型，只保留最重要的
            other_types = [
                ('shop', ['mall', 'supermarket'], '🛍️'),
                ('amenity', ['hospital', 'school', 'bank'], '🏢'),
                ('natural', ['beach', 'peak'], '🌿')
            ]
            
            found_names = set()
            
            for category, types, emoji in other_types:
                if len(places) >= 6:
                    break
                    
                for place_type in types:
                    if len(places) >= 6:
                        break
                        
                    params = {
                        'format': 'json',
                        category: place_type,
                        'limit': 2,
                        'bounded': 1,
                        'viewbox': bbox,
                        'accept-language': 'zh-CN,zh,en'
                    }
                    
                    try:
                        response = requests.get(search_url, params=params, headers=headers, timeout=3)
                        if response.status_code == 200:
                            results = response.json()
                            
                            for result in results:
                                name = result.get('display_name', '').split(',')[0].strip()
                                if name and name not in found_names and len(name) > 2:
                                    place_info = f"{emoji} {name} ({self._translate_place_type(place_type)})"
                                    places.append(place_info)
                                    found_names.add(name)
                                    
                                    if len(places) >= 6:
                                        break
                        
                        time.sleep(0.1)
                        
                    except:
                        continue
                        
        except Exception as e:
            places.append(f"其他地点搜索失败: {str(e)}")
            
        return places[:6]
        
    def _translate_cuisine(self, cuisine):
        """翻译料理类型"""
        cuisine_map = {
            'chinese': '中餐', 'japanese': '日料', 'korean': '韩餐', 
            'italian': '意大利菜', 'french': '法餐', 'american': '美式',
            'thai': '泰菜', 'indian': '印度菜', 'mexican': '墨西哥菜',
            'pizza': '披萨', 'burger': '汉堡', 'coffee': '咖啡',
            'seafood': '海鲜', 'barbecue': '烧烤', 'vegetarian': '素食'
        }
        return cuisine_map.get(cuisine.lower(), cuisine)
        
    def _translate_amenity(self, amenity):
        """翻译设施类型"""
        amenity_map = {
            'restaurant': '餐厅', 'fast_food': '快餐', 'cafe': '咖啡厅',
            'bar': '酒吧', 'pub': '酒馆', 'food_court': '美食广场',
            'ice_cream': '冰淇淋店', 'bakery': '面包店', 'confectionery': '糖果店'
        }
        return amenity_map.get(amenity, amenity)
        
    def _get_attraction_category(self, result, category, attr_type):
        """获取景点类别"""
        category_map = {
            'attraction': '景点', 'museum': '博物馆', 'gallery': '美术馆',
            'viewpoint': '观景点', 'monument': '纪念碑', 'memorial': '纪念馆',
            'artwork': '艺术品', 'zoo': '动物园', 'theme_park': '主题公园',
            'theatre': '剧院', 'cinema': '电影院', 'arts_centre': '艺术中心',
            'park': '公园', 'garden': '花园', 'nature_reserve': '自然保护区',
            'castle': '城堡', 'ruins': '遗址', 'archaeological_site': '考古遗址'
        }
        return category_map.get(attr_type, attr_type)
        
    def _translate_place_type(self, place_type):
        """翻译地点类型"""
        type_map = {
            'mall': '购物中心', 'supermarket': '超市', 'department_store': '百货店',
            'hospital': '医院', 'school': '学校', 'university': '大学',
            'bank': '银行', 'post_office': '邮局', 'place_of_worship': '宗教场所',
            'beach': '海滩', 'peak': '山峰', 'cave': '洞穴'
        }
        return type_map.get(place_type, place_type)
        
    def add_location_to_tags(self):
        """将选中的位置信息添加到标签"""
        selection = self.location_listbox.curselection()
        if not selection:
            messagebox.showwarning("警告", "请先选择一个位置")
            return
            
        location = self.location_listbox.get(selection[0])
        
        # 跳过分类标题行和特殊提示行
        if (location.startswith("===") or "搜索失败" in location or 
            location.startswith("❌") or location.startswith("📍 此图片没有") or
            location.startswith("🖼️ 可以尝试") or location.startswith("•") or
            location.startswith("👆") or location.startswith("💡")):
            messagebox.showwarning("警告", "请选择具体的位置信息，不能选择分类标题或提示信息")
            return
            
        # 清理位置文本，去掉emoji前缀和距离信息
        location_text = location
        
        # 处理新格式的位置信息
        if ' - ' in location:
            # 去掉距离信息（如 "- 500米内"）
            location_text = location.split(' - ')[0]
            
        # 去掉emoji前缀
        if ': ' in location_text:
            location_text = location_text.split(': ', 1)[1]
        elif ' ' in location_text and location_text.startswith(('📍', '🌏', '🏛️', '🏙️', '🏘️', '🛣️', '🏢', '🏪', '🛍️', '🎯', '🔍', '🍽️', '⛪', '🌿', '📝')):
            location_text = location_text.split(' ', 1)[1]
            
        # 去掉括号中的类型信息（如 "(餐厅)" 或 "(置信度: 0.95)"）
        if '(' in location_text and ')' in location_text:
            location_text = location_text.split('(')[0].strip()
            
        # 添加位置标签前缀
        tag = f"位置: {location_text}"
        
        # 检查是否已存在
        current_tags = list(self.tags_listbox.get(0, tk.END))
        if tag not in current_tags:
            self.tags_listbox.insert(tk.END, tag)
            messagebox.showinfo("成功", f"位置信息已添加到标签: {location_text}")
        else:
            messagebox.showwarning("警告", "该位置标签已存在")
            
    def copy_location(self):
        """复制选中的位置信息到剪贴板"""
        selection = self.location_listbox.curselection()
        if not selection:
            messagebox.showwarning("警告", "请先选择一个位置")
            return
            
        location = self.location_listbox.get(selection[0])
        
        # 跳过分类标题行
        if location.startswith("===") or "搜索失败" in location:
            messagebox.showwarning("警告", "请选择具体的位置信息，不能复制分类标题")
            return
        
        # 复制到剪贴板
        self.root.clipboard_clear()
        self.root.clipboard_append(location)
        messagebox.showinfo("成功", "位置信息已复制到剪贴板")
        
    def write_location_to_exif(self):
        """将选中的位置信息写入EXIF"""
        # 检查是否有当前图片
        if not self.current_image_path:
            messagebox.showwarning("警告", "请先选择一张图片")
            return
            
        # 检查是否选择了位置
        selection = self.location_listbox.curselection()
        if not selection:
            messagebox.showwarning("警告", "请先选择一个位置")
            return
            
        location = self.location_listbox.get(selection[0])
        
        # 跳过分类标题行和错误信息
        if location.startswith("===") or "搜索失败" in location or "正在" in location:
            messagebox.showwarning("警告", "请选择具体的位置信息，不能选择分类标题或状态信息")
            return
        
        # 确认对话框
        result = messagebox.askyesno(
            "确认写入EXIF", 
            f"是否将以下位置信息写入图片的EXIF数据？\n\n{location}\n\n注意：这将修改原始图片文件，建议先备份！"
        )
        
        if not result:
            return
            
        try:
            # 创建备份
            backup_path = self._create_backup_file()
            
            # 清理位置信息（移除emoji和距离信息）
            clean_location = self._clean_location_text(location)
            
            # 写入EXIF
            self._write_exif_location(clean_location)
            
            # 准备详细的成功信息
            ascii_version = self._to_ascii_description(clean_location)
            success_message = f"""位置信息已成功写入EXIF！

原始位置：{clean_location}
ASCII版本：{ascii_version}
备份文件：{backup_path}

写入的EXIF字段：
• ImageDescription: {ascii_version}
• UserComment: 完整中文信息
• Artist: {clean_location}
• Copyright: Location: {clean_location}

请重新加载图片查看EXIF变化。"""
            
            # 成功提示
            messagebox.showinfo("写入成功", success_message)
            
            # 重新加载EXIF数据
            self.load_exif_data()
            
        except Exception as e:
            messagebox.showerror("写入失败", f"写入EXIF时发生错误：\n\n{str(e)}")
            
    def _create_backup_file(self):
        """创建原始文件的备份"""
        import shutil
        
        # 获取原文件的目录和名称
        directory = os.path.dirname(self.current_image_path)
        filename = os.path.basename(self.current_image_path)
        name, ext = os.path.splitext(filename)
        
        # 生成备份文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"{name}_backup_{timestamp}{ext}"
        backup_path = os.path.join(directory, backup_filename)
        
        # 复制文件
        shutil.copy2(self.current_image_path, backup_path)
        
        return backup_filename
        
    def _clean_location_text(self, location):
        """清理位置文本，移除emoji和多余信息"""
        import re
        
        # 移除emoji
        emoji_pattern = re.compile("["
                                   u"\U0001F600-\U0001F64F"  # emoticons
                                   u"\U0001F300-\U0001F5FF"  # symbols & pictographs
                                   u"\U0001F680-\U0001F6FF"  # transport & map symbols
                                   u"\U0001F1E0-\U0001F1FF"  # flags (iOS)
                                   u"\U00002702-\U000027B0"
                                   u"\U000024C2-\U0001F251"
                                   "]+", flags=re.UNICODE)
        clean_text = emoji_pattern.sub('', location).strip()
        
        # 移除距离信息 (如 "- 200米内")
        clean_text = re.sub(r'\s*-\s*\d+米内\s*$', '', clean_text).strip()
        
        # 移除括号内的类型信息（保留中文描述）
        clean_text = re.sub(r'\s*\([^)]*\)\s*', ' ', clean_text).strip()
        
        # 清理多余空格
        clean_text = re.sub(r'\s+', ' ', clean_text).strip()
        
        return clean_text
        
    def _write_exif_location(self, location_text):
        """将位置信息写入EXIF，支持中文字符"""
        try:
            # 读取现有EXIF数据
            exif_dict = piexif.load(self.current_image_path)
            
            # 准备要写入的数据
            current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # 确保0th段存在
            if "0th" not in exif_dict:
                exif_dict["0th"] = {}
                
            # 确保Exif段存在
            if "Exif" not in exif_dict:
                exif_dict["Exif"] = {}
            
            # 方法1：尝试写入ASCII兼容的ImageDescription
            try:
                # 尝试转换为ASCII，如果失败则使用拼音或英文
                description_ascii = self._to_ascii_description(location_text)
                exif_dict["0th"][piexif.ImageIFD.ImageDescription] = description_ascii.encode('ascii')
            except UnicodeEncodeError:
                # 如果包含中文，使用备用英文描述
                description_ascii = f"Location: {len(location_text)} chars"
                exif_dict["0th"][piexif.ImageIFD.ImageDescription] = description_ascii.encode('ascii')
            
            # 方法2：UserComment支持UTF-8编码（正确的编码标识符）
            comment = f"位置：{location_text} | 添加时间：{current_time} | 工具：图片信息管理器"
            comment_bytes = comment.encode('utf-8')
            # 使用UNICODE编码标识符支持中文
            user_comment = b'UNICODE\x00' + comment_bytes
            exif_dict["Exif"][piexif.ExifIFD.UserComment] = user_comment
            
            # 方法3：Artist字段存储位置信息（支持UTF-8）
            exif_dict["0th"][piexif.ImageIFD.Artist] = location_text.encode('utf-8')
            
            # 方法4：Software使用英文
            software_info = "PictureInfoManager v2.1"
            exif_dict["0th"][piexif.ImageIFD.Software] = software_info.encode('ascii')
            
            # 方法5：Copyright字段存储额外信息
            copyright_info = f"Location: {location_text}"
            exif_dict["0th"][piexif.ImageIFD.Copyright] = copyright_info.encode('utf-8')
            
            # 转换EXIF数据为字节
            exif_bytes = piexif.dump(exif_dict)
            
            # 写入文件
            piexif.insert(exif_bytes, self.current_image_path)
            
        except Exception as e:
            raise Exception(f"EXIF写入失败：{str(e)}")
    
    def _to_ascii_description(self, text):
        """将中文文本转换为ASCII兼容的描述"""
        try:
            # 尝试拼音转换
            pinyin_text = self._chinese_to_pinyin(text)
            if pinyin_text and pinyin_text != text:
                return pinyin_text
            
            # 尝试Unicode标准化
            import unicodedata
            ascii_text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
            
            if ascii_text.strip():
                return ascii_text.strip()
            else:
                # 如果转换失败，使用英文替代
                return f"Chinese Location ({len(text)} chars)"
                
        except:
            return f"Location ({len(text)} chars)"
    
    def _chinese_to_pinyin(self, text):
        """简单的中文转拼音（基础版本）"""
        try:
            # 常见地名的拼音映射
            pinyin_map = {
                '北京': 'Beijing', '上海': 'Shanghai', '广州': 'Guangzhou', '深圳': 'Shenzhen',
                '天津': 'Tianjin', '重庆': 'Chongqing', '南京': 'Nanjing', '杭州': 'Hangzhou',
                '成都': 'Chengdu', '西安': 'Xian', '武汉': 'Wuhan', '青岛': 'Qingdao',
                '大连': 'Dalian', '宁波': 'Ningbo', '厦门': 'Xiamen', '福州': 'Fuzhou',
                '济南': 'Jinan', '长沙': 'Changsha', '郑州': 'Zhengzhou', '石家庄': 'Shijiazhuang',
                '太原': 'Taiyuan', '沈阳': 'Shenyang', '长春': 'Changchun', '哈尔滨': 'Harbin',
                '昆明': 'Kunming', '南宁': 'Nanning', '银川': 'Yinchuan', '西宁': 'Xining',
                '兰州': 'Lanzhou', '乌鲁木齐': 'Urumqi', '拉萨': 'Lhasa', '呼和浩特': 'Hohhot',
                '海口': 'Haikou', '三亚': 'Sanya', '香港': 'Hong Kong', '澳门': 'Macao',
                '台北': 'Taipei', '高雄': 'Kaohsiung',
                '餐厅': 'Restaurant', '酒店': 'Hotel', '商场': 'Mall', '公园': 'Park',
                '医院': 'Hospital', '学校': 'School', '银行': 'Bank', '超市': 'Supermarket',
                '地铁': 'Subway', '机场': 'Airport', '火车站': 'Railway Station', '汽车站': 'Bus Station',
                '博物馆': 'Museum', '图书馆': 'Library', '体育馆': 'Stadium', '影院': 'Cinema',
                '咖啡厅': 'Cafe', '书店': 'Bookstore', '药店': 'Pharmacy', '加油站': 'Gas Station',
                '路': 'Road', '街': 'Street', '巷': 'Lane', '大道': 'Avenue',
                '区': 'District', '市': 'City', '省': 'Province', '县': 'County'
            }
            
            # 优先匹配完整词汇
            for chinese, pinyin in pinyin_map.items():
                if chinese in text:
                    text = text.replace(chinese, pinyin)
            
            # 移除剩余的中文字符，保留英文和数字
            import re
            result = re.sub(r'[\u4e00-\u9fff]+', '', text)
            result = re.sub(r'\s+', ' ', result).strip()
            
            return result if result else f"Chinese Location"
            
        except:
            return text
        
    def start_image_recognition(self):
        """启动图像识别定位"""
        if not self.current_image_path:
            messagebox.showwarning("警告", "请先选择一张图片")
            return
            
        if not self.ocr_engine:
            messagebox.showerror("错误", "OCR引擎未初始化，请检查PaddleOCR安装")
            return
            
        # 更新按钮状态
        self.image_recognition_button.config(text="🖼️ 识别中...", state="disabled")
        self.location_listbox.delete(0, tk.END)
        self.location_listbox.insert(tk.END, "🖼️ 正在分析图片...")
        self.location_listbox.insert(tk.END, "📝 提取文字信息...")
        
        # 设置超时恢复机制
        self._recognition_start_time = time.time()
        self.root.after(60000, self._check_recognition_timeout)  # 60秒超时检查
        
        # 在新线程中执行图像识别
        import threading
        thread = threading.Thread(target=self._image_recognition_thread)
        thread.daemon = True
        thread.start()
        
    def _image_recognition_thread(self):
        """在后台线程中执行图像识别"""
        try:
            # 标记识别开始
            self._recognition_completed = False
            
            # 提取图片中的文字
            self.root.after(0, self._update_recognition_progress, "🔍 识别图片中的文字...")
            extracted_texts = self._extract_text_from_image()
            
            if not extracted_texts:
                self.root.after(0, self._update_recognition_results, ["❌ 未在图片中识别到可用文字"])
                return
                
            # 搜索位置信息
            self.root.after(0, self._update_recognition_progress, "🌍 根据文字线索搜索位置...")
            location_results = self._search_location_by_text(extracted_texts)
            
            # 标记识别完成
            self._recognition_completed = True
            
            # 更新结果
            self.root.after(0, self._update_recognition_results, location_results)
            
        except Exception as e:
            self._recognition_completed = True
            self.root.after(0, self._update_recognition_results, [f"❌ 图像识别失败: {str(e)}"])
            
    def _extract_text_from_image(self):
        """从图片中提取文字"""
        try:
            # 读取图片
            img = cv2.imread(self.current_image_path)
            if img is None:
                return []
            
            # 图片预处理：调整尺寸避免过大
            height, width = img.shape[:2]
            max_size = 3000
            if max(height, width) > max_size:
                if height > width:
                    new_height = max_size
                    new_width = int(width * (max_size / height))
                else:
                    new_width = max_size
                    new_height = int(height * (max_size / width))
                img = cv2.resize(img, (new_width, new_height), interpolation=cv2.INTER_AREA)
                print(f"📏 图片调整: {width}x{height} → {new_width}x{new_height}")
                
            # 使用OCR识别文字
            # 兼容不同版本的PaddleOCR参数
            try:
                # 尝试新版本的调用方式（不使用cls参数）
                result = self.ocr_engine.ocr(img)
            except Exception as e:
                # 如果失败，尝试其他参数组合
                try:
                    result = self.ocr_engine.ocr(img, use_textline_orientation=True)
                except:
                    # 最简单的调用方式
                    result = self.ocr_engine.ocr(img)
            
            extracted_texts = []
            if result and result[0]:
                for line in result[0]:
                    try:
                        if len(line) >= 2 and len(line[1]) >= 2:
                            text = line[1][0]  # 获取识别的文字
                            confidence = line[1][1]  # 获取置信度
                            
                            # 降低置信度阈值，过滤太短的文字
                            if confidence > 0.3 and len(text.strip()) > 1:
                                # 排除纯数字和单个字符
                                text_clean = text.strip()
                                if len(text_clean) >= 2 and not text_clean.isdigit():
                                    extracted_texts.append({
                                        'text': text_clean,
                                        'confidence': confidence
                                    })
                    except (IndexError, ValueError, TypeError):
                        # 跳过格式异常的结果
                        continue
                            
            # 按置信度排序
            extracted_texts.sort(key=lambda x: x['confidence'], reverse=True)
            
            print(f"📝 识别到 {len(extracted_texts)} 段有效文字")
            return extracted_texts
            
        except Exception as e:
            print(f"文字提取失败: {str(e)}")
            return []
            
    def _search_location_by_text(self, extracted_texts):
        """根据提取的文字搜索位置"""
        location_results = []
        
        try:
            # 添加识别到的文字信息
            location_results.append("=== 🔤 识别到的文字 ===")
            
            useful_texts = []
            for i, text_info in enumerate(extracted_texts[:10]):  # 最多显示10个
                text = text_info['text']
                confidence = text_info['confidence']
                
                # 过滤掉一些无用的文字
                if self._is_useful_text(text):
                    location_results.append(f"📝 {text} (置信度: {confidence:.2f})")
                    useful_texts.append(text)
                    
            if not useful_texts:
                location_results.append("❌ 未找到有用的位置文字信息")
                return location_results
                
            location_results.append("")
            location_results.append("=== 🔍 位置搜索结果 ===")
            
            # 使用识别到的文字搜索位置
            search_results = []
            for text in useful_texts[:5]:  # 最多搜索前5个文字
                try:
                    # 在搜索引擎中搜索位置
                    locations = self._search_text_locations(text)
                    search_results.extend(locations)
                    
                    time.sleep(1)  # 避免请求过于频繁
                    
                except Exception as e:
                    continue
                    
            if search_results:
                for result in search_results[:10]:  # 最多显示10个结果
                    location_results.append(result)
            else:
                location_results.append("❌ 未找到相关位置信息")
                location_results.append("💡 建议:")
                location_results.append("• 尝试手动搜索识别到的文字")
                location_results.append("• 查看是否有更清晰的招牌或标识")
                
        except Exception as e:
            location_results.append(f"❌ 位置搜索失败: {str(e)}")
            
        return location_results
        
    def _is_useful_text(self, text):
        """判断文字是否对位置搜索有用"""
        # 过滤掉太短的文字
        if len(text) < 2:
            return False
            
        # 过滤掉纯数字
        if text.isdigit():
            return False
            
        # 过滤掉常见的无用词汇
        useless_words = ['的', '了', '是', '在', '有', '和', '与', '或', '但', '则', '就', '都', '要', '会', '能', '可']
        if text in useless_words:
            return False
            
        # 保留可能有用的文字（店名、地名、建筑名等）
        useful_patterns = ['店', '酒店', '宾馆', '餐厅', '咖啡', '银行', '医院', '学校', '公园', '广场', '大厦', '商场', '超市', '街', '路', '区', '市', '省', '县']
        for pattern in useful_patterns:
            if pattern in text:
                return True
                
        # 如果包含中文且长度适中，也认为可能有用
        if len(text) >= 3 and len(text) <= 20:
            chinese_chars = sum(1 for char in text if '\u4e00' <= char <= '\u9fff')
            if chinese_chars > 0:
                return True
                
        return False
        
    def _search_text_locations(self, text):
        """根据文字搜索具体位置"""
        locations = []
        
        try:
            # 使用Nominatim API搜索位置
            search_url = "https://nominatim.openstreetmap.org/search"
            params = {
                'q': text,
                'format': 'json',
                'limit': 3,
                'countrycodes': 'cn',  # 限制在中国范围内搜索
                'accept-language': 'zh-CN,zh,en'
            }
            
            headers = {
                'User-Agent': 'PictureInfoManager/1.0'
            }
            
            response = requests.get(search_url, params=params, headers=headers, timeout=10)
            
            if response.status_code == 200:
                results = response.json()
                
                for result in results:
                    display_name = result.get('display_name', '')
                    if display_name:
                        location_info = f"📍 {display_name.split(',')[0]} ({text})"
                        if location_info not in locations:
                            locations.append(location_info)
                            
        except Exception as e:
            print(f"文字位置搜索失败: {str(e)}")
            
        return locations
        
    def _update_recognition_progress(self, message):
        """更新识别进度"""
        if hasattr(self, 'location_listbox') and self.location_listbox.size() > 0:
            # 更新最后一行的进度信息
            self.location_listbox.delete(self.location_listbox.size() - 1)
            self.location_listbox.insert(tk.END, message)
            
    def _update_recognition_results(self, results):
        """更新识别结果"""
        self.location_listbox.delete(0, tk.END)
        
        if not results:
            self.location_listbox.insert(tk.END, "❌ 图像识别无结果")
        else:
            # 添加识别成功提示
            useful_results = [r for r in results if not r.startswith('===') and not r.startswith('❌') and r.strip()]
            self.location_listbox.insert(tk.END, f"✅ 图像识别完成，找到 {len(useful_results)} 条线索")
            self.location_listbox.insert(tk.END, "")
            
            for result in results:
                self.location_listbox.insert(tk.END, result)
                
        # 恢复按钮状态
        self.image_recognition_button.config(text="🖼️ 图像识别定位", state="normal")
        
    def _check_recognition_timeout(self):
        """检查识别是否超时"""
        if hasattr(self, '_recognition_completed') and self._recognition_completed:
            return  # 识别已完成
            
        if hasattr(self, '_recognition_start_time'):
            elapsed = time.time() - self._recognition_start_time
            if elapsed >= 60:  # 60秒超时
                # 超时处理
                self.location_listbox.delete(0, tk.END)
                self.location_listbox.insert(tk.END, "⚠️ 图像识别超时")
                self.location_listbox.insert(tk.END, "可能的原因:")
                self.location_listbox.insert(tk.END, "• 图片过大或复杂")
                self.location_listbox.insert(tk.END, "• 网络连接较慢")
                self.location_listbox.insert(tk.END, "• OCR处理时间过长")
                self.location_listbox.insert(tk.END, "")
                self.location_listbox.insert(tk.END, "建议:")
                self.location_listbox.insert(tk.END, "• 尝试使用更清晰的图片")
                self.location_listbox.insert(tk.END, "• 重新点击图像识别按钮")
                
                # 恢复按钮状态
                self.image_recognition_button.config(text="🖼️ 图像识别定位", state="normal")
                self._recognition_completed = True
    
    def setup_file_manager(self, parent_frame):
        """设置文件管理器"""
        # 当前路径显示
        path_frame = ttk.Frame(parent_frame)
        path_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(path_frame, text="当前路径:").pack(anchor=tk.W)
        self.current_path_var = tk.StringVar()
        self.current_path_var.set(os.path.expanduser("~"))  # 默认用户主目录
        
        path_display_frame = ttk.Frame(path_frame)
        path_display_frame.pack(fill=tk.X, pady=(2, 0))
        
        self.path_entry = ttk.Entry(path_display_frame, textvariable=self.current_path_var, state="readonly")
        self.path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        
        ttk.Button(path_display_frame, text="📁", command=self.browse_folder, width=3).pack(side=tk.RIGHT)
        
        # 快捷按钮
        shortcut_frame = ttk.Frame(parent_frame)
        shortcut_frame.pack(fill=tk.X, padx=5, pady=(0, 5))
        
        ttk.Button(shortcut_frame, text="🏠", command=self.go_home, width=3).pack(side=tk.LEFT, padx=(0, 2))
        ttk.Button(shortcut_frame, text="🖼️", command=self.go_pictures, width=3).pack(side=tk.LEFT, padx=(0, 2))
        ttk.Button(shortcut_frame, text="⬆️", command=self.go_parent, width=3).pack(side=tk.LEFT)
        
        # 文件树
        tree_frame = ttk.Frame(parent_frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=(0, 5))
        
        # 滚动条
        tree_scroll = ttk.Scrollbar(tree_frame)
        tree_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 文件树视图
        self.file_tree = ttk.Treeview(tree_frame, yscrollcommand=tree_scroll.set, selectmode="browse")
        self.file_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tree_scroll.config(command=self.file_tree.yview)
        
        # 配置列
        self.file_tree.configure(columns=(), show="tree")
        
        # 绑定事件
        self.file_tree.bind("<<TreeviewSelect>>", self.on_file_select)
        self.file_tree.bind("<Double-1>", self.on_file_double_click)
        
        # 图片文件扩展名
        self.image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp'}
        
        # 初始化文件树
        self.refresh_file_tree()
        
    def go_home(self):
        """返回用户主目录"""
        home_path = os.path.expanduser("~")
        self.current_path_var.set(home_path)
        self.refresh_file_tree()
        
    def go_pictures(self):
        """前往图片文件夹"""
        pictures_path = os.path.join(os.path.expanduser("~"), "Pictures")
        if os.path.exists(pictures_path):
            self.current_path_var.set(pictures_path)
        else:
            # 如果Pictures文件夹不存在，尝试其他常见位置
            for alt_path in [
                os.path.join(os.path.expanduser("~"), "图片"),
                os.path.join(os.path.expanduser("~"), "照片"),
                os.path.expanduser("~")
            ]:
                if os.path.exists(alt_path):
                    self.current_path_var.set(alt_path)
                    break
        self.refresh_file_tree()
        
    def go_parent(self):
        """前往父目录"""
        current_path = self.current_path_var.get()
        parent_path = os.path.dirname(current_path)
        if parent_path != current_path:  # 不是根目录
            self.current_path_var.set(parent_path)
            self.refresh_file_tree()
            
    def browse_folder(self):
        """浏览选择文件夹"""
        folder = filedialog.askdirectory(initialdir=self.current_path_var.get())
        if folder:
            self.current_path_var.set(folder)
            self.refresh_file_tree()
            
    def refresh_file_tree(self):
        """刷新文件树"""
        # 清空现有内容
        for item in self.file_tree.get_children():
            self.file_tree.delete(item)
            
        current_path = self.current_path_var.get()
        
        try:
            if not os.path.exists(current_path):
                self.file_tree.insert("", "end", text="❌ 路径不存在", values=("error",))
                return
                
            items = []
            
            # 添加文件夹
            for item in os.listdir(current_path):
                item_path = os.path.join(current_path, item)
                try:
                    if os.path.isdir(item_path):
                        # 检查是否包含图片文件
                        has_images = self.folder_has_images(item_path)
                        icon = "📁🖼️" if has_images else "📁"
                        items.append((icon, item, "folder", item_path))
                except (PermissionError, OSError):
                    continue
                    
            # 添加图片文件
            for item in os.listdir(current_path):
                item_path = os.path.join(current_path, item)
                try:
                    if os.path.isfile(item_path):
                        _, ext = os.path.splitext(item.lower())
                        if ext in self.image_extensions:
                            items.append(("🖼️", item, "image", item_path))
                except (PermissionError, OSError):
                    continue
                    
            # 排序：文件夹在前，然后按名称排序
            items.sort(key=lambda x: (x[2] != "folder", x[1].lower()))
            
            # 添加到树视图
            for icon, name, item_type, path in items:
                display_text = f"{icon} {name}"
                self.file_tree.insert("", "end", text=display_text, values=(item_type, path))
                
            if not items:
                self.file_tree.insert("", "end", text="📂 空文件夹", values=("empty",))
                
        except PermissionError:
            self.file_tree.insert("", "end", text="❌ 无权限访问", values=("error",))
        except Exception as e:
            self.file_tree.insert("", "end", text=f"❌ 错误: {str(e)}", values=("error",))
            
    def folder_has_images(self, folder_path, max_check=10):
        """检查文件夹是否包含图片文件（快速检查，只检查前几个文件）"""
        try:
            count = 0
            for item in os.listdir(folder_path):
                if count >= max_check:  # 限制检查数量以提高性能
                    break
                item_path = os.path.join(folder_path, item)
                if os.path.isfile(item_path):
                    _, ext = os.path.splitext(item.lower())
                    if ext in self.image_extensions:
                        return True
                count += 1
            return False
        except (PermissionError, OSError):
            return False
            
    def on_file_select(self, event):
        """文件选择事件"""
        selection = self.file_tree.selection()
        if not selection:
            return
            
        item = self.file_tree.item(selection[0])
        values = item['values']
        
        if len(values) >= 2:
            item_type, item_path = values[0], values[1]
            
            # 更新状态栏（如果需要）
            if item_type == "image":
                # 这里可以显示图片的基本信息，比如文件大小等
                pass
                
    def on_file_double_click(self, event):
        """文件双击事件"""
        selection = self.file_tree.selection()
        if not selection:
            return
            
        item = self.file_tree.item(selection[0])
        values = item['values']
        
        if len(values) >= 2:
            item_type, item_path = values[0], values[1]
            
            if item_type == "folder":
                # 进入文件夹
                self.current_path_var.set(item_path)
                self.refresh_file_tree()
            elif item_type == "image":
                # 加载图片
                self.load_image_from_path(item_path)
                
    def load_image_from_path(self, image_path):
        """从路径加载图片"""
        try:
            # 设置当前图片路径
            self.current_image_path = image_path
            
            # 加载和显示图片
            self.load_image()
            
            # 加载EXIF数据（包含GPS数据处理）
            self.load_exif_data()
            
            # 加载标签数据
            self.load_image_tags()
            
            print(f"✅ 已加载图片: {os.path.basename(image_path)}")
            
        except Exception as e:
            messagebox.showerror("错误", f"加载图片失败: {str(e)}")
            print(f"❌ 加载图片失败: {str(e)}")

def main():
    root = tk.Tk()
    app = PictureInfoManager(root)
    root.mainloop()

if __name__ == "__main__":
    main()

