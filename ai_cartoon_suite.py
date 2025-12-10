import customtkinter as ctk
import cv2
import numpy as np
from PIL import Image, ImageTk, ImageDraw, ImageFont
import threading
import random
import os
import sys

# --- إعداد النافذة ---
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")

app = ctk.CTk()
app.geometry("1400x950")
app.title("AI Cartoon Studio | Final Ultimate Edition 💎")

# --- المتغيرات العامة ---
global_original_full = None   # الصورة الأصلية بدقة كاملة
global_preview_img = None     # نسخة مصغرة للعرض السريع
global_best_preview = None    # أفضل نتيجة عرض
global_best_params = {}      
is_running = False
stop_event = False           

# --- ذاكرة الذكاء الاصطناعي (AI Memory) ---
ai_memory = {
    # إعدادات قوية للبدء
    "Cinema": {'sp': 35, 'sr': 55, 'c': 5, 'sat': 1.7},
    "Classic": {'colors': 8, 'blur': 5, 'c': 6},
    "Sketch": {'blur_g': 21}
}

# --- 1. محركات المعالجة (The Engines) ---

def apply_style_logic(img, mode, p):
    """تطبيق الفلاتر بذكاء مع الحفاظ على الملامح"""
    
    if mode == "Cinema":
        # 1. التسطيح (MeanShift)
        painted = cv2.pyrMeanShiftFiltering(img, sp=p['sp'], sr=p['sr'])
        
        # 2. تعزيز الألوان
        hsv = cv2.cvtColor(painted, cv2.COLOR_BGR2HSV)
        h, s, v = cv2.split(hsv)
        s = cv2.multiply(s, p['sat'])
        v = cv2.multiply(v, 1.15) # إضاءة
        base = cv2.cvtColor(cv2.merge([h, s, v]), cv2.COLOR_HSV2BGR)
        
        # 3. استخراج الملامح من الصورة الأصلية (Inking)
        gray_orig = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        gray_clean = cv2.medianBlur(gray_orig, 3)
        edges = cv2.adaptiveThreshold(gray_clean, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 9, p['c'])
        
        # الدمج
        return cv2.bitwise_and(base, base, mask=edges)

    elif mode == "Classic":
        # تقليل الألوان (K-Means)
        data = np.float32(img).reshape((-1, 3))
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
        k = int(p['colors'])
        _, label, center = cv2.kmeans(data, k, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS)
        center = np.uint8(center)
        base = center[label.flatten()].reshape(img.shape)
        base = cv2.medianBlur(base, p['blur'])
        
        # حواف
        gray_orig = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        edges = cv2.adaptiveThreshold(gray_orig, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 9, p['c'])
        
        return cv2.bitwise_and(base, base, mask=edges)

    elif mode == "Sketch":
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        inv = 255 - gray
        k = p['blur_g'] if p['blur_g'] % 2 == 1 else p['blur_g'] + 1
        blur = cv2.GaussianBlur(inv, (k, k), 0)
        sketch = cv2.divide(gray, 255 - blur, scale=256)
        return cv2.cvtColor(sketch, cv2.COLOR_GRAY2BGR)
    
    return img

def calculate_score(img):
    """دالة تقييم عدوانية تبحث عن الألوان القوية"""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    sat = np.mean(hsv[:,:,1])
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    std = np.std(gray)
    
    # عقوبة للصورة الباهتة
    if sat < 60: return -2000 
    
    # المكافأة
    return (sat * 3.0) + (std * 1.2)

# --- 2. حلقة الـ AI (Training Loop) ---

def ai_process_loop():
    global global_best_preview, global_best_params, is_running, ai_memory
    
    mode = combo_mode.get()
    current_params = ai_memory[mode].copy()
    best_score = -999999
    
    # عدد المحاولات (كلما زاد، زادت الدقة)
    generations = 100 
    
    for i in range(generations):
        if stop_event: break
        
        # تحديث الواجهة
        app.after(0, lambda idx=i: lbl_status.configure(text=f"AI Training | Gen {idx+1}/{generations} | Mode: {mode}"))
        app.after(0, lambda idx=i: progress.set((idx+1)/generations))
        # الطفرات الجينية (Mutations)
        temp_p = current_params.copy()
        
        if mode == "Cinema":
            if random.random() > 0.4: temp_p['sp'] = random.choice([25, 35, 45, 55, 65])
            if random.random() > 0.4: temp_p['sr'] = random.choice([40, 50, 60, 70])
            if random.random() > 0.4: temp_p['sat'] = random.choice([1.5, 1.7, 1.9, 2.1, 2.3])
            if random.random() > 0.4: temp_p['c'] = random.randint(3, 8)
        elif mode == "Classic":
            if random.random() > 0.5: temp_p['colors'] = random.choice([6, 8, 10, 12])
            if random.random() > 0.5: temp_p['blur'] = random.choice([3, 5, 7, 9])
            if random.random() > 0.5: temp_p['c'] = random.randint(3, 9)
        elif mode == "Sketch":
            if random.random() > 0.5: temp_p['blur_g'] = random.choice([15, 21, 25, 31, 45, 55])

        try:
            # معالجة النسخة المصغرة للسرعة
            processed = apply_style_logic(global_preview_img, mode, temp_p)
            score = calculate_score(processed)

            if score > best_score:
                best_score = score
                global_best_preview = processed
                global_best_params = temp_p
                current_params = temp_p
                
                # حفظ في الذاكرة
                ai_memory[mode] = temp_p
                
                # عرض النتيجة
                stats = " | ".join([f"{k}:{v}" for k,v in temp_p.items()])
                app.after(0, lambda p=processed, s=stats: display_pil(Image.fromarray(cv2.cvtColor(p, cv2.COLOR_BGR2RGB)), lbl_result, f"AI Genes: {s}"))
                print(f"Gen {i}: New Best Score {score:.0f}")

        except Exception as e:
            pass

    is_running = False
    app.after(0, finish_ui_state)

def finish_ui_state():
    btn_start.configure(state="normal", text="تحسين إضافي ♻️")
    btn_load.configure(state="normal")
    btn_camera.configure(state="normal")
    btn_stop.configure(state="disabled")
    btn_save.configure(state="normal")
    combo_mode.configure(state="normal")
    lbl_status.configure(text="اكتملت المعالجة. جاهز لحفظ HD.")
    progress.set(1.0)

# --- 3. دوال التحميل والكاميرا والحفظ ---

def process_loaded_image(img):
    global global_original_full, global_preview_img
    if img is not None:
        if img.shape[2] == 4: img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        
        # حفظ الأصلية (Full HD)
        global_original_full = img
        
        # إنشاء نسخة عرض مصغرة (Preview) للسرعة
        h, w = img.shape[:2]
        scale = 800 / w if w > 800 else 1.0 
        global_preview_img = cv2.resize(img, (int(w * scale), int(h * scale)))
        
        # عرض
        img_rgb = cv2.cvtColor(global_preview_img, cv2.COLOR_BGR2RGB)
        display_pil(Image.fromarray(img_rgb), lbl_original, "Original Input")
        
        btn_start.configure(state="normal")
        lbl_status.configure(text="تم تحميل الصورة بنجاح")
        progress.set(0)

def load_image_action():
    try:
        file_path = ctk.filedialog.askopenfilename(filetypes=[("Images", "*.jpg;*.png;*.jpeg;*.webp")])
        if file_path:
            # قراءة المسارات العربية
            stream = open(file_path, "rb")
            bytes = bytearray(stream.read())
            numpyarray = np.asarray(bytes, dtype=np.uint8)
            img = cv2.imdecode(numpyarray, cv2.IMREAD_UNCHANGED)
            process_loaded_image(img)
    except Exception as e:
        print(f"Error: {e}")
        lbl_status.configure(text="خطأ في التحميل")

def open_camera_action():
    def camera_thread():
        cap = cv2.VideoCapture(0)
        
        # تسريع الكاميرا (HD 720p)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        
        if not cap.isOpened():
            app.after(0, lambda: lbl_status.configure(text="خطأ: الكاميرا غير متوفرة!"))
            return

        window_name = "Camera Feed - 'S' to Save, 'Q' to Quit"
        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
        while True:
            ret, frame = cap.read()
            if not ret: break
            cv2.imshow(window_name, frame)
            
            key = cv2.waitKey(10) & 0xFF
            if key == ord('s'):
                app.after(0, lambda f=frame: process_loaded_image(f))
                app.after(0, lambda: lbl_status.configure(text="تم التقاط الصورة!"))
                break
            elif key == ord('q'):
                app.after(0, lambda: lbl_status.configure(text="تم إلغاء الكاميرا."))
                break
            # إغلاق النافذة من X
            if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                break
                
        cap.release()
        cv2.destroyAllWindows()

    lbl_status.configure(text="جار تشغيل الكاميرا...")
    threading.Thread(target=camera_thread, daemon=True).start()

# --- دالة الحفظ المصححة (Threaded Safe Save) ---
def save_hd_action():
    if global_original_full is None:
        lbl_status.configure(text="لا توجد صورة للحفظ!")
        return

    # إذا لم تتوفر إعدادات، نستخدم الذاكرة
    final_params = global_best_params
    if not final_params:
        mode = combo_mode.get()
        final_params = ai_memory[mode]

    try:
        path = ctk.filedialog.asksaveasfilename(
            confirmoverwrite=True,
            defaultextension=".jpg",
            filetypes=[("JPEG", "*.jpg"), ("PNG", "*.png")]
        )
        
        if path:
            if not path.lower().endswith(('.jpg', '.jpeg', '.png')): path += ".jpg"
            
            # تشغيل الحفظ في Thread لمنع التجميد
            def run_save():
                try:
                    app.after(0, lambda: lbl_status.configure(text="جاري المعالجة HD... (يرجى الانتظار) ⏳"))
                    app.after(0, lambda: btn_save.configure(state="disabled"))
                    
                    # 1. حماية من الصور العملاقة (Resize if too big)
                    img_to_process = global_original_full.copy()
                    h, w = img_to_process.shape[:2]
                    max_dim = 2500 # حد آمن للدقة العالية
                    
                    if w > max_dim or h > max_dim:
                        scale = max_dim / max(w, h)
                        new_w, new_h = int(w * scale), int(h * scale)
                        img_to_process = cv2.resize(img_to_process, (new_w, new_h), interpolation=cv2.INTER_AREA)
                        print(f"Resized for safety: {new_w}x{new_h}")
                    
                    # 2. تطبيق الفلتر على الصورة الكبيرة
                    mode = combo_mode.get()
                    hd_result = apply_style_logic(img_to_process, mode, final_params)
                    
                    # 3. الحفظ (دعم عربي)
                    is_success, im_buf_arr = cv2.imencode(".jpg", hd_result)
                    if is_success:
                        with open(path, "wb") as f:
                            im_buf_arr.tofile(f)
                        app.after(0, lambda: lbl_status.configure(text="تم الحفظ بنجاح! 🎉"))
                    else:
                        app.after(0, lambda: lbl_status.configure(text="فشل الحفظ (خطأ تقني)."))

                except Exception as e:
                    print(f"Save Error: {e}")
                    app.after(0, lambda: lbl_status.configure(text="حدث خطأ أثناء الحفظ"))
                finally:
                    app.after(0, lambda: btn_save.configure(state="normal"))

            threading.Thread(target=run_save, daemon=True).start()
            
    except Exception as e:
        print(f"Dialog Error: {e}")

# --- باقي دوال التحكم والعرض ---

def start_ai_thread():
    global is_running, stop_event
    if not is_running:
        is_running = True
        stop_event = False
        btn_start.configure(state="disabled")
        btn_load.configure(state="disabled")
        btn_camera.configure(state="disabled")
        btn_stop.configure(state="normal")
        btn_save.configure(state="disabled")
        combo_mode.configure(state="disabled")
        threading.Thread(target=ai_process_loop, daemon=True).start()

def stop_process_action():
    global stop_event
    if is_running:
        stop_event = True
        lbl_status.configure(text="جاري الإيقاف...")

def reset_memory_action():
    global ai_memory
    ai_memory = {
        "Cinema": {'sp': 35, 'sr': 55, 'c': 5, 'sat': 1.7},
        "Classic": {'colors': 8, 'blur': 5, 'c': 6},
        "Sketch": {'blur_g': 21}
    }
    lbl_status.configure(text="تم تصفير الذاكرة 🧠")

def display_pil(pil_img, label_widget, text_overlay=None):
    draw = ImageDraw.Draw(pil_img)
    w, h = pil_img.size
    
    if text_overlay:
        try:
            font = ImageFont.truetype("arial.ttf", 20)
        except:
            font = ImageFont.load_default()
        draw.rectangle([(0,0), (w, 40)], fill=(0,0,0,160))
        draw.text((10, 10), text_overlay, font=font, fill="#00ADB5")

    # ضبط الحجم لعدم الطغيان على الشاشة
    max_w, max_h = 550, 450
    aspect_ratio = w / h
    
    if aspect_ratio > 1:
        new_w = min(w, max_w)
        new_h = int(new_w / aspect_ratio)
    else:
        new_h = min(h, max_h)
        new_w = int(new_h * aspect_ratio)
        
    if new_w > max_w:
        new_w = max_w
        new_h = int(new_w / aspect_ratio)
    if new_h > max_h:
        new_h = max_h
        new_w = int(new_h * aspect_ratio)
        
    pil_img = pil_img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    
    img_tk = ImageTk.PhotoImage(pil_img)
    label_widget.configure(image=img_tk, text="")
    label_widget.image = img_tk

# --- 4. بناء الواجهة ---

main_scroll = ctk.CTkScrollableFrame(app)
main_scroll.pack(fill="both", expand=True)

header = ctk.CTkFrame(main_scroll, fg_color="transparent")
header.pack(fill="x", pady=20)
ctk.CTkLabel(header, text="AI CARTOON STUDIO", font=("Segoe UI", 36, "bold")).pack()
ctk.CTkLabel(header, text="Ultimate Edition (Fixed Save & Cam) 💎📷", font=("Arial", 14), text_color="#00ADB5").pack()

toolbar = ctk.CTkFrame(main_scroll, fg_color="#2B2B2B")
toolbar.pack(pady=10, padx=20, fill="x")

ctk.CTkLabel(toolbar, text="Mode:", font=("Arial", 14, "bold")).pack(side="left", padx=15, pady=10)
combo_mode = ctk.CTkComboBox(toolbar, values=["Cinema", "Classic", "Sketch"], width=150)
combo_mode.set("Cinema")
combo_mode.pack(side="left", padx=5)

btn_reset = ctk.CTkButton(toolbar, text="Reset Memory 🧠", command=reset_memory_action, fg_color="#444", width=120)
btn_reset.pack(side="left", padx=10)

view_container = ctk.CTkFrame(main_scroll, fg_color="transparent", height=500)
view_container.pack(fill="both", expand=True, padx=20, pady=10)

frame_left = ctk.CTkFrame(view_container, width=550, height=450)
frame_left.pack(side="left", fill="both", expand=True, padx=10)
frame_left.pack_propagate(False) 
lbl_original = ctk.CTkLabel(frame_left, text="📂 Load Image or Open Camera")
lbl_original.pack(expand=True, pady=20)

frame_right = ctk.CTkFrame(view_container, width=550, height=450)
frame_right.pack(side="right", fill="both", expand=True, padx=10)
frame_right.pack_propagate(False)
lbl_result = ctk.CTkLabel(frame_right, text="Waiting for AI...")
lbl_result.pack(expand=True, pady=20)

controls = ctk.CTkFrame(main_scroll, height=120, fg_color="#1A1A1A")
controls.pack(fill="x", padx=20, pady=20)

btn_frame_left = ctk.CTkFrame(controls, fg_color="transparent")
btn_frame_left.pack(side="left", padx=20, pady=20)

btn_load = ctk.CTkButton(btn_frame_left, text="Load Image 📂", command=load_image_action, font=("Arial", 14, "bold"), height=45, width=130)
btn_load.pack(side="left", padx=5)

btn_camera = ctk.CTkButton(btn_frame_left, text="Open Camera 📷", command=open_camera_action, font=("Arial", 14, "bold"), height=45, width=140, fg_color="#8E44AD")
btn_camera.pack(side="left", padx=5)
status_frame = ctk.CTkFrame(controls, fg_color="transparent")
status_frame.pack(side="left", fill="x", expand=True, padx=20)

lbl_status = ctk.CTkLabel(status_frame, text="System Ready", font=("Consolas", 14))
lbl_status.pack(anchor="w")
progress = ctk.CTkProgressBar(status_frame)
progress.set(0)
progress.pack(fill="x", pady=5)

btn_stop = ctk.CTkButton(controls, text="STOP ⏹️", command=stop_process_action, state="disabled", fg_color="#C0392B", width=80, height=45)
btn_stop.pack(side="right", padx=10)

btn_save = ctk.CTkButton(controls, text="Save HD 💾", command=save_hd_action, state="disabled", fg_color="#F39C12", font=("Arial", 15, "bold"), height=45)
btn_save.pack(side="right", padx=10)

btn_start = ctk.CTkButton(controls, text="Start AI 🚀", command=start_ai_thread, state="disabled", fg_color="#27AE60", font=("Arial", 15, "bold"), height=45)
btn_start.pack(side="right", padx=10)

app.mainloop()