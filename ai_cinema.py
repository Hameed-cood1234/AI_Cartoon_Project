import customtkinter as ctk
import cv2
import numpy as np
from PIL import Image, ImageTk, ImageDraw, ImageFont
import threading
import random
import sys

# --- إعداد النافذة ---
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("green")

app = ctk.CTk()
app.geometry("1200x800")
app.title("AI Cartoon Cinema | النسخة السينمائية الثقيلة")

# --- المتغيرات العامة ---
global_original_img = None
global_best_img = None
is_running = False

# --- 🧠 العقل الذكي الجديد (Cinema Core) ---

def apply_cinema_cartoon(img, p):
    # 1. تقليل الحجم للمعالجة الثقيلة (MeanShift بطيء جداً)
    # لازم نشتغل على نسخة مصغرة وبعدين نكبرها اذا ردنا سرعة، بس هنا راح نضغط عالمعالج
    h, w = img.shape[:2]
    
    # 2. الخوارزمية الثقيلة: Mean Shift Filtering
    # p['sp']: النطاق المكاني (شكد يدمج بكسلات قريبة)
    # p['sr']: نطاق الألوان (شكد يدمج الوان متشابهة)
    # هذه الخطوة هي اللي تسوي تأثير "الرسم الزيتي" او الكارتون المسطح
    painted = cv2.pyrMeanShiftFiltering(img, sp=p['sp'], sr=p['sr'])
    
    # 3. تحويل للألوان الرمادية لاستخراج الحواف
    gray = cv2.cvtColor(painted, cv2.COLOR_BGR2GRAY)
    
    # 4. الحواف (Edges) - نستخدم تباين ذكي
    # p['block']: حجم المنطقة
    # p['c']: مقدار العزل
    edges = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, p['block'], p['c'])
    
    # 5. تعزيز الألوان (Saturation Boost)
    # نحول لنظام HSV ونرفع التشبع
    hsv = cv2.cvtColor(painted, cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)
    s = cv2.multiply(s, p['sat_boost']) # زيادة التشبع
    v = cv2.multiply(v, 1.1)            # زيادة الإضاءة قليلاً
    final_hsv = cv2.merge([h, s, v])
    vibrant = cv2.cvtColor(final_hsv, cv2.COLOR_HSV2BGR)
    
    # 6. الدمج النهائي (دمج الرسمة الملونة مع الخطوط السوداء)
    # نستخدم Bitwise AND
    final = cv2.bitwise_and(vibrant, vibrant, mask=edges)
    
    return final

def calculate_cinema_score(img):
    # دالة التقييم: نريد صورة "مسطحة" (Flat) ألوانها قوية، وخطوطها واضحة
    
    # 1. قوة الألوان
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    saturation = np.mean(hsv[:,:,1])
    
    # 2. التباين (نريده عالي عند الحواف، وناصي بالمناطق المسطحة)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    edges_count = np.count_nonzero(gray < 50) # حساب كمية الخطوط السوداء
    
    # المعادلة: نريد تشبع عالي + خطوط معقولة (مو شخبطة هواي)
    score = saturation * 2.0
    
    # اذا الصورة صارت سودة كلش (فشل الفلتر)، نعاقبها
    if np.mean(gray) < 50:
        score -= 5000
        
    return score

def ai_process_loop():
    global global_best_img, is_running
    best_score = -999999
    
    # الجينات (المعاملات) - لاحظ القيم الجديدة الخاصة بـ MeanShift
    # sp: 10-40 (كل ما زاد، زاد التسطيح)
    # sr: 20-60 (كل ما زاد، قلت الألوان وصارت كتل)
    params = {
        'sp': 15, 'sr': 30, 
        'block': 9, 'c': 7, 
        'sat_boost': 1.5
    }
    
    generations = 30 # قللنا العدد لأن المعالجة ثقيلة
    
    for i in range(generations):
        lbl_status.configure(text=f"معالجة ثقيلة: جيل {i+1} / {generations}")
        progress.set((i+1)/generations)
        
        # الطفرة (تغيير القيم)
        temp_p = params.copy()
        
        # تغييرات عشوائية للبحث عن أفضل رسمة
        if random.random() > 0.4: temp_p['sp'] = random.choice([10, 15, 20, 25, 30])
        if random.random() > 0.4: temp_p['sr'] = random.choice([20, 30, 40, 50])
        if random.random() > 0.5: temp_p['block'] = random.choice([7, 9, 11, 13]) # لازم فردي
        if random.random() > 0.5: temp_p['c'] = random.randint(2, 10)
        if random.random() > 0.4: temp_p['sat_boost'] = random.choice([1.2, 1.5, 1.8, 2.0])
        
        try:
            processed = apply_cinema_cartoon(global_original_img, temp_p)
            score = calculate_cinema_score(processed)
            
            if score > best_score:best_score = score
            global_best_img = processed
            params = temp_p
            
            app.after(0, update_display_result, global_best_img)
            print(f"Gen {i}: Best SP={params['sp']}, SR={params['sr']}, Score={score:.0f}")
                
        except Exception as e:
            print(e)
            pass
            
    is_running = False
    btn_save.configure(state="normal")
    btn_start.configure(state="normal", text="إعادة المحاولة 🔄")
    btn_load.configure(state="normal")
    lbl_status.configure(text="تم الإنتاج السينمائي! 🎬")

# --- واجهة المستخدم ---

def load_image_action():
    global global_original_img
    file_path = ctk.filedialog.askopenfilename(filetypes=[("Images", "*.jpg;*.png;*.jpeg")])
    if file_path:
        img = cv2.imread(file_path)
        if img is not None:
            # تصغير الصورة ضروري جداً هنا لأن MeanShift ثقيل
            h, w = img.shape[:2]
            if w > 600: 
                scale = 600 / w
                img = cv2.resize(img, (600, int(h * scale)))
                
            global_original_img = img
            update_display_original(global_original_img)
            btn_start.configure(state="normal")
            lbl_status.configure(text="الصورة جاهزة (تم ضغط الحجم للمعالجة)")

def start_ai_thread():
    global is_running
    if not is_running:
        is_running = True
        btn_start.configure(state="disabled", text="جاري الرسم...")
        btn_load.configure(state="disabled")
        threading.Thread(target=ai_process_loop, daemon=True).start()

def save_action():
    path = ctk.filedialog.asksaveasfilename(defaultextension=".jpg", filetypes=[("JPEG", "*.jpg")])
    if path and global_best_img is not None:
        final = add_watermark(global_best_img, "AI Cinema Cartoon")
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

main_scroll = ctk.CTkScrollableFrame(app)
main_scroll.pack(fill="both", expand=True)

header = ctk.CTkFrame(main_scroll, height=60, fg_color="transparent")
header.pack(fill="x", pady=15)
ctk.CTkLabel(header, text="AI Cartoon Cinema 🎬", font=("Segoe UI", 32, "bold")).pack()
ctk.CTkLabel(header, text="تقنية Mean-Shift الثقيلة", font=("Arial", 14), text_color="#00FF00").pack()

frames_container = ctk.CTkFrame(main_scroll, fg_color="transparent")
frames_container.pack(expand=True, fill="both", padx=20, pady=5)

frame_orig = ctk.CTkFrame(frames_container)
frame_orig.pack(side="left", expand=True, fill="both", padx=10)
ctk.CTkLabel(frame_orig, text="الأصلية", font=("Arial", 16, "bold")).pack(pady=5)
lbl_img_original = ctk.CTkLabel(frame_orig, text="⬇️ الصورة هنا")
lbl_img_original.pack(expand=True, pady=20)
frame_res = ctk.CTkFrame(frames_container)
frame_res.pack(side="right", expand=True, fill="both", padx=10)
ctk.CTkLabel(frame_res, text="النتيجة السينمائية", font=("Arial", 16, "bold"), text_color="#4CC9F0").pack(pady=5)
lbl_img_result = ctk.CTkLabel(frame_res, text="انتظار المعالجة...")
lbl_img_result.pack(expand=True, pady=20)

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

btn_start = ctk.CTkButton(controls, text="بدء الرسم 🎨", command=start_ai_thread, state="disabled", font=("Arial", 16), width=150, height=40, fg_color="#3A0CA3")
btn_start.pack(side="right", padx=20, pady=20)

app.mainloop()