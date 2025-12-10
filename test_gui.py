import customtkinter as ctk

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

app = ctk.CTk()
app.geometry("400x300")
app.title("اختبار الواجهة")

label = ctk.CTkLabel(app, text="هل ترى هذا النص؟", font=("Arial", 24))
label.pack(pady=50)

button = ctk.CTkButton(app, text="نعم أراه!", command=lambda: print("الواجهة تعمل!"))
button.pack(pady=20)

print("بدأ تشغيل النافذة...")
app.mainloop()