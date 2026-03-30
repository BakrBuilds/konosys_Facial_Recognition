import tkinter as tk
from tkinter import messagebox, ttk
from PIL import Image, ImageTk
import cv2
import joblib
import numpy as np
from keras_facenet import FaceNet
import datetime
import csv
import os

# Load models
model = joblib.load("backend/model_knn.pkl")
label_encoder = joblib.load("backend/label_encoder.pkl")
embedder = FaceNet()

# Attendance tracker
attendance = set()

# Liste de tous les étudiants connus
known_students = set(label_encoder.classes_)

# Tkinter setup
root = tk.Tk()
root.title("Attendance System Konosys 2030")
root.geometry("800x600")
root.configure(bg="#2C3E50")
icon = Image.open("icons/euromed.png")  # Replace with your icon file path
root.iconphoto(False, ImageTk.PhotoImage(icon))

# Frame for video and buttons
frame = tk.Frame(root, bg="#2C3E50")
frame.pack(padx=20, pady=20, fill="both", expand=True)

video_label = tk.Label(frame, bg="#2C3E50")
video_label.pack()

cap = cv2.VideoCapture(0)
running = False
take_photo_flag = False

def update_frame():
    global take_photo_flag

    if not running:
        return

    ret, frame = cap.read()
    if not ret:
        return

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    faces = embedder.extract(rgb, threshold=0.6)

    for face in faces:
        x, y, w, h = map(int, face['box'])
        face_img = rgb[y:y+h, x:x+w]

        if face_img.size == 0:
            continue

        try:
            embedding = embedder.embeddings([face_img])[0]

            # Get KNN prediction + distance
            distances, indices = model.kneighbors([embedding], n_neighbors=1)
            min_distance = distances[0][0]

            # Define a threshold (adjust based on your data)
            DISTANCE_THRESHOLD = 0.9  # Example value, tune this

            if min_distance < DISTANCE_THRESHOLD:
                pred = model.predict([embedding])[0]
                label = label_encoder.inverse_transform([pred])[0]

                # If photo capture requested
                if take_photo_flag:
                    attendance.add(label)
                    messagebox.showinfo("Photo Captured", f"Photo captured for: {label}")
                    take_photo_flag = False

                # Display recognized name
                cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
                cv2.putText(frame, label, (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
            else:
                # Face is too far from known embeddings → "Unknown"
                if take_photo_flag:
                    messagebox.showinfo("Unknown Face", "This person is not in the database.")
                    take_photo_flag = False

                cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 0, 255), 2)
                cv2.putText(frame, "Unknown", (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)

        except Exception as e:
            print("Recognition error:", e)
            cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 0, 255), 2)
            cv2.putText(frame, "Unknown", (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)

    # Convert frame to ImageTk
    img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    imgtk = ImageTk.PhotoImage(image=img)
    video_label.imgtk = imgtk
    video_label.configure(image=imgtk)
    video_label.after(1000, update_frame)

def start_attendance():
    global running
    running = True
    update_frame()

def stop_attendance():
    global running
    running = False
    show_results()
    save_attendance_to_csv()
    attendance.clear()  # reset after saving

def show_results():
    total_students = len(known_students)
    present_students = len(attendance)
    absent_students = total_students - present_students
    attendance_rate = (present_students / total_students) * 100 if total_students > 0 else 0

    absents = known_students - attendance

    if not attendance:
        messagebox.showinfo("Attendance", "No one was recognized.")
    else:
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        present_result = "\n".join(sorted(attendance))
        absent_result = "\n".join(sorted(absents))

        stats_message = (
            f"Time: {now}\n\n"
            f"--- Present Students ({present_students}) ---\n{present_result}\n\n"
            f"--- Absent Students ({absent_students}) ---\n{absent_result}\n\n"
            f"--- Statistics ---\n"
            f"Total Students: {total_students}\n"
            f"Attendance Rate: {attendance_rate:.2f}%"
        )

        messagebox.showinfo("Attendance Summary", stats_message)

def save_attendance_to_csv():
    now = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    filename = f"attendance_{now}.csv"

    absents = known_students - attendance  # Those who are not in the attendance list

    with open(filename, mode='w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow(["Name", "Status"])

        for student in sorted(known_students):
            status = "Present" if student in attendance else "Absent"
            writer.writerow([student, status])

    print(f"Attendance saved to {filename}")

def take_photo():
    global take_photo_flag
    take_photo_flag = True  # Set flag to capture on next frame

# GUI Buttons with ttk styling
style = ttk.Style()
style.configure("TButton",
                font=("Arial", 14),
                padding=10,
                relief="flat",
                width=15)
style.map("TButton",
          background=[('active', '#4CAF50')])

# Frame for buttons
button_frame = tk.Frame(frame, bg="#2C3E50")
button_frame.pack(pady=20)

start_btn = ttk.Button(button_frame, text="Start Camera", command=start_attendance)
start_btn.grid(row=0, column=0, padx=10)

photo_btn = ttk.Button(button_frame, text="Take Photo", command=take_photo)
photo_btn.grid(row=0, column=1, padx=10)

stop_btn = ttk.Button(button_frame, text="Stop Attendance", command=stop_attendance)
stop_btn.grid(row=0, column=2, padx=10)

# Run the application
root.mainloop()

cap.release()
cv2.destroyAllWindows()