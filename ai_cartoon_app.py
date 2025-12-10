import customtkinter as ctk
import cv2
import numpy as np
from PIL import Image, ImageTk, ImageDraw, ImageFont
import threading
import random
import sys

# --- إعداد النافذة ---
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")

app = ctk.CTk()
app.geometry("1100x700") # حجم ابتدائي مناسب لأغلب الشاشات
app.title("AI Cartoon Ultimate | Scrollable Edition")

# --- المتغيرات العامة ---
global_original_img = None
global_best_img = None
is_running = False

# --- 🧠 العقل الذكي (AI Brain) ---

def boost_colors(img, factor):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype("float32")
    (h, s, v) = cv2.split(hsv)
    s = s * factor
    s = np.clip(s, 0, 255)
    hsv = cv2.merge([h, s, v])
    return cv2.cvtColor(hsv.astype("uint8"), cv2.COLOR_HSV2BGR)

def apply_pro_cartoon(img, p):
    # 1. تعزيز الألوان
    vibrant = boost_colors(img, p['sat_boost'])
    
    # 2. تنعيم
    smooth = vibrant
    for _ in range(p['smooth_iter']):
        smooth = cv2.bilateralFilter(smooth, d=9, sigmaColor=75, sigmaSpace=75)
    
    # 3. تقليل الألوان
    data = np.float32(smooth).reshape((-1, 3))
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    k = p['colors']
    _, label, center = cv2.kmeans(data, k, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS)
    center = np.uint8(center)
    quantized = center[label.flatten()].reshape(smooth.shape)
    
    # 4. الحواف
    gray = cv2.cvtColor(vibrant, cv2.COLOR_BGR2GRAY)
    blur = cv2.medianBlur(gray, p['blur_k'])
    edges = cv2.adaptiveThreshold(blur, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, p['block'], p['c'])
    
    # 5. الدمج
    final = cv2.bitwise_and(quantized, quantized, mask=edges)
    return final

def calculate_pro_score(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    saturation = np.mean(hsv[:,:,1])
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    contrast = np.std(gray)
    if saturation < 40: return -1000
    return (saturation * 2.0) + (contrast * 1.0)

def ai_process_loop():
    global global_best_img, is_running
    best_score = -999999
    
    params = {
        'blur_k': 5, 'block': 9, 'c': 9, 
        'colors': 8, 'sat_boost': 1.5, 'smooth_iter': 1
    }
    
    generations = 50
    
    for i in range(generations):
        lbl_status.configure(text=f"محاولة: {i+1} / {generations}")
        progress.set((i+1)/generations)
        
        temp_p = params.copy()
        if random.random() > 0.4: temp_p['colors'] = random.choice([8, 12, 16, 24])
        if random.random() > 0.4: temp_p['sat_boost'] = random.choice([1.2, 1.5, 1.8, 2.0])
        if random.random() > 0.5: temp_p['blur_k'] = random.choice([3, 5, 7])
        if random.random() > 0.5: temp_p['block'] = random.choice([9, 11, 13])
        if random.random() > 0.5: temp_p['c'] = random.randint(2, 9)
        if random.random() > 0.6: temp_p['smooth_iter'] = random.choice([1, 2])
        
        try:
            processed = apply_pro_cartoon(global_original_img, temp_p)
            score = calculate_pro_score(processed)
            
            if score > best_score:
                best_score = score
                global_best_img = processed
                params = temp_p
                app.after(0, update_display_result, global_best_img)
                print(f"New Best! Score: {score:.2f}")
                
        except Exception:
            pass
            
    is_running = False
    btn_save.configure(state="normal")
    btn_start.configure(state="normal", text="تحسين إضافي ✨")
    btn_load.configure(state="normal")
    lbl_status.configure(text="تم الوصول لأفضل نتيجة! 🎨")

# --- واجهة المستخدم ---

def load_image_action():
    global global_original_img
    file_path = ctk.filedialog.askopenfilename(filetypes=[("Images", "*.jpg;*.png;*.jpeg")])
    if file_path:
        img = cv2.imread(file_path)
        if img is not None:
            h, w = img.shape[:2]
            if w > 800: # تصغير للعرض والمعالجة السريعة
                scale = 800 / w
                img = cv2.resize(img, (800, int(h * scale)))
                
            global_original_img = img
            update_display_original(global_original_img)
            btn_start.configure(state="normal")
            lbl_status.configure(text="جاهز للبدء")

def start_ai_thread():
    global is_running
    if not is_running:
        is_running = True
        btn_start.configure(state="disabled", text="جاري المعالجة...")
        btn_load.configure(state="disabled")
        threading.Thread(target=ai_process_loop, daemon=True).start()

def save_action():
    path = ctk.filedialog.asksaveasfilename(defaultextension=".jpg", filetypes=[("JPEG", "*.jpg")])
    if path and global_best_img is not None:
        final = add_watermark(global_best_img, "AI Cartoon Ultimate")
        cv2.imwrite(path, cv2.cvtColor(np.array(final), cv2.COLOR_RGB2BGR))
        lbl_status.configure(text="تم الحفظ!")

def add_watermark(cv_img, text):
    img_rgb = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
    pil = Image.fromarray(img_rgb).convert("RGBA")
    txt_layer = Image.new("RGBA", pil.size, (255,255,255,0))
    d = ImageDraw.Draw(txt_layer)
    f = ImageFont.load_default()
    d.text((pil.size[0]-140, pil.size[1]-25), text, fill=(255,255,255,200), font=f)
    return Image.alpha_composite(pil, txt_layer).convert("RGB")

def update_display_original(cv_img):
    display_helper(cv_img, lbl_img_original)

def update_display_result(cv_img):
    display_helper(cv_img, lbl_img_result)

def display_helper(cv_img, label_widget):
    img_rgb = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
    im_pil = Image.fromarray(img_rgb)
    # تقليل حجم العرض لضمان عدم خروج الصورة عن الشاشة
    target_h = 400 
    w, h = im_pil.size
    aspect = w / h
    target_w = int(target_h * aspect)
    try:
        im_pil = im_pil.resize((target_w, target_h), Image.Resampling.LANCZOS)
    except:
        im_pil = im_pil.resize((target_w, target_h), Image.ANTIALIAS)
    img_tk = ImageTk.PhotoImage(im_pil)
    label_widget.configure(image=img_tk, text="")
    label_widget.image = img_tk

# --- بناء التصميم (مع Scrollbar) ---

# 1. الإطار الرئيسي القابل للتمرير (هذا هو المستطيل الي يصعد وينزل)
main_scroll = ctk.CTkScrollableFrame(app)
main_scroll.pack(fill="both", expand=True)

# 2. الهيدر (داخل السكرول)
header = ctk.CTkFrame(main_scroll, height=60, fg_color="transparent")
header.pack(fill="x", pady=15)
ctk.CTkLabel(header, text="AI Cartoon Ultimate 🖌️", font=("Segoe UI", 32, "bold")).pack()
ctk.CTkLabel(header, text="النسخة الاحترافية", font=("Arial", 14), text_color="gray").pack()

# 3. حاوية الصور (داخل السكرول)
frames_container = ctk.CTkFrame(main_scroll, fg_color="transparent")
frames_container.pack(expand=True, fill="both", padx=20, pady=5)

frame_orig = ctk.CTkFrame(frames_container)
frame_orig.pack(side="left", expand=True, fill="both", padx=10)
ctk.CTkLabel(frame_orig, text="الأصلية", font=("Arial", 16, "bold")).pack(pady=5)
lbl_img_original = ctk.CTkLabel(frame_orig, text="⬇️ الصورة هنا")
lbl_img_original.pack(expand=True, pady=20)

frame_res = ctk.CTkFrame(frames_container)
frame_res.pack(side="right", expand=True, fill="both", padx=10)
ctk.CTkLabel(frame_res, text="النتيجة", font=("Arial", 16, "bold"), text_color="#4CC9F0").pack(pady=5)
lbl_img_result = ctk.CTkLabel(frame_res, text="النتيجة...")
lbl_img_result.pack(expand=True, pady=20)

# 4. أدوات التحكم (داخل السكرول)
controls = ctk.CTkFrame(main_scroll, height=120)
controls.pack(fill="x", padx=30, pady=30)

btn_load = ctk.CTkButton(controls, text="تحميل صورة 📂", command=load_image_action, font=("Arial", 16), width=150, height=40)
btn_load.pack(side="left", padx=20, pady=20)

progress = ctk.CTkProgressBar(controls, width=300, height=15)
progress.set(0)
progress.pack(side="left", padx=20, pady=25)
lbl_status = ctk.CTkLabel(controls, text="النظام جاهز", font=("Arial", 14))
lbl_status.pack(side="left", padx=10)

btn_save = ctk.CTkButton(controls, text="حفظ 💾", command=save_action, state="disabled", font=("Arial", 16), width=150, height=40, fg_color="#F72585")
btn_save.pack(side="right", padx=20, pady=20)

btn_start = ctk.CTkButton(controls, text="بدء التحويل 🚀", command=start_ai_thread, state="disabled", font=("Arial", 16), width=150, height=40, fg_color="#3A0CA3")
btn_start.pack(side="right", padx=20, pady=20)

app.mainloop()