import cv2
import pickle
import numpy as np
import os
import sys
import threading
import customtkinter as ctk
from CTkMessagebox import CTkMessagebox

# --- FONCTION POUR LES CHEMINS D'ACCÈS (PyInstaller) ---
def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# --- Fonction de sauvegarde (inchangée) ---
def save_to_pkl_threaded(faces_data, labels_data, parent_window=None):
    try:
        if not os.path.exists('data'):
            os.makedirs('data')
        with open('data/faces_data.pkl', 'wb') as f:
            pickle.dump(faces_data, f)
        with open('data/names.pkl', 'wb') as f:
            pickle.dump(labels_data, f)
        if parent_window:
            CTkMessagebox(title="Succès",
                          message="Données enregistrées localement avec succès ✅",
                          icon="check", option_1="OK")
    except Exception as e:
        if parent_window:
            CTkMessagebox(title="Erreur",
                          message=f"Échec de la sauvegarde : {e}",
                          icon="cancel", option_1="Fermer")

# --- Collecte d’un nouvel employé (MODIFIÉ POUR SAUVEGARDER UNE PHOTO) ---
def collect_new_face(name):
    if os.path.exists('data/names.pkl'):
        with open('data/names.pkl', 'rb') as f:
            LABELS = pickle.load(f)
        with open('data/faces_data.pkl', 'rb') as f:
            FACES = pickle.load(f)
        if name in LABELS:
            CTkMessagebox(title="Erreur", message=f"L'employé '{name}' existe déjà ❌",
                          icon="cancel", option_1="Fermer")
            return
    else:
        FACES = np.array([])
        LABELS = []

    video = cv2.VideoCapture(0)
    model_file = resource_path("data/res10_300x300_ssd_iter_140000.caffemodel")
    config_file = resource_path("data/deploy.prototxt")
    net = cv2.dnn.readNetFromCaffe(config_file, model_file)
    
    faces_data_session = []
    TOTAL_SAMPLES = 200

    # --- NOUVEAU : Création du dossier pour les photos de profil ---
    profile_photo_saved = False
    photos_dir = 'data/employee_photos'
    if not os.path.exists(photos_dir):
        os.makedirs(photos_dir)

    info_window = ctk.CTkToplevel()
    info_window.title("Collecte des échantillons")
    info_window.geometry("450x250")
    info_window.transient()
    label_info = ctk.CTkLabel(info_window, text=f"Collecte pour {name}\n\nVeuillez regarder la caméra et tourner\nLENTEMENT la tête de gauche à droite,\net de haut en bas.", font=("Segoe UI", 16))
    label_info.pack(pady=20)
    progress = ctk.CTkProgressBar(info_window, width=350)
    progress.set(0)
    progress.pack(pady=20)

    while len(faces_data_session) < TOTAL_SAMPLES:
        ret, frame = video.read()
        if not ret:
            break

        h, w = frame.shape[:2]
        blob = cv2.dnn.blobFromImage(cv2.resize(frame, (300, 300)), 1.0, (300, 300), (104.0, 177.0, 123.0))
        net.setInput(blob)
        detections = net.forward()

        for i in range(0, detections.shape[2]):
            confidence = detections[0, 0, i, 2]
            if confidence > 0.6:
                box = detections[0, 0, i, 3:7] * np.array([w, h, w, h])
                (startX, startY, endX, endY) = box.astype("int")
                
                startX, startY = max(0, startX), max(0, startY)
                endX, endY = min(w - 1, endX), min(h - 1, endY)
                if startX >= endX or startY >= endY:
                    continue

                crop_img = frame[startY:endY, startX:endX]
                
                # --- NOUVEAU : Sauvegarde de la photo de profil (une seule fois) ---
                if not profile_photo_saved and crop_img.size > 0:
                    photo_path = os.path.join(photos_dir, f"{name}.jpg")
                    cv2.imwrite(photo_path, crop_img)
                    profile_photo_saved = True

                gray_crop = cv2.cvtColor(crop_img, cv2.COLOR_BGR2GRAY)
                resized_img = cv2.resize(gray_crop, (32, 32))

                if len(faces_data_session) < TOTAL_SAMPLES:
                    faces_data_session.append(resized_img)
                    progress.set(len(faces_data_session) / TOTAL_SAMPLES)
                
                text = f"{len(faces_data_session)}/{TOTAL_SAMPLES}"
                cv2.putText(frame, text, (startX, startY - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (50, 50, 255), 2)
                cv2.rectangle(frame, (startX, startY), (endX, endY), (50, 50, 255), 2)
                break 

        cv2.imshow("Collecte des visages (q pour quitter)", frame)
        k = cv2.waitKey(1)
        if k == ord('q'):
            break

    video.release()
    cv2.destroyAllWindows()
    info_window.destroy()

    if len(faces_data_session) < TOTAL_SAMPLES:
        CTkMessagebox(title="Avertissement",
                          message=f"Collecte annulée. Seulement {len(faces_data_session)} échantillons collectés ⚠️",
                          icon="warning", option_1="OK")
        return

    faces_data_session = np.asarray(faces_data_session).reshape(TOTAL_SAMPLES, -1)
    labels_session = [name] * TOTAL_SAMPLES

    if FACES.size == 0:
        FACES = faces_data_session
        LABELS = labels_session
    else:
        FACES = np.append(FACES, faces_data_session, axis=0)
        LABELS.extend(labels_session)

    save_thread = threading.Thread(target=save_to_pkl_threaded, args=(FACES, LABELS, info_window.master))
    save_thread.start()