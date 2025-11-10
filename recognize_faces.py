from sklearn.neighbors import KNeighborsClassifier
import cv2
import numpy as np  
import os
import pickle
from datetime import datetime, timedelta
import firebase_admin
from firebase_admin import credentials, db
import tkinter as tk
import sys
import time 

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

try:
    if not firebase_admin._apps:
        cred = credentials.Certificate(resource_path('data/serviceAccountKey.json')) 
        database_url = 'https://systeme-de-pointage-9d289-default-rtdb.firebaseio.com/'
        firebase_admin.initialize_app(cred, {'databaseURL': database_url})
except Exception as e:
    print(f"Erreur de connexion Firebase : {e}")

def format_timedelta(duration: timedelta):
    total_seconds = int(duration.total_seconds())
    h, m = divmod(total_seconds // 60, 60)
    return f"{h}h {m}m" if h > 0 else f"{m} minutes"

def overlay_image_alpha(img, img_overlay, pos, alpha_mask):
    """Superpose img_overlay sur img à la position pos, en utilisant le canal alpha."""
    x, y = pos
    y1, y2 = max(0, y), min(img.shape[0], y + img_overlay.shape[0])
    x1, x2 = max(0, x), min(img.shape[1], x + img_overlay.shape[1])
    y1_o, y2_o = max(0, -y), min(img_overlay.shape[0], img.shape[0] - y)
    x1_o, x2_o = max(0, -x), min(img_overlay.shape[1], img.shape[1] - x)
    if y1 >= y2 or x1 >= x2 or y1_o >= y2_o or x1_o >= x2_o:
        return
    img_crop = img[y1:y2, x1:x2]
    img_overlay_crop = img_overlay[y1_o:y2_o, x1_o:x2_o]
    alpha = alpha_mask[y1_o:y2_o, x1_o:x2_o, np.newaxis]
    alpha_inv = 1.0 - alpha
    img_crop[:] = alpha * img_overlay_crop + alpha_inv * img_crop

def start_recognition():

    with open('data/names.pkl', 'rb') as f: LABELS = pickle.load(f)
    with open('data/faces_data.pkl', 'rb') as f: FACES = pickle.load(f)

    video = cv2.VideoCapture(0)
    model_file = resource_path("data/res10_300x300_ssd_iter_140000.caffemodel")
    config_file = resource_path("data/deploy.prototxt")
    net = cv2.dnn.readNetFromCaffe(config_file, model_file)
    knn = KNeighborsClassifier(n_neighbors=5, metric='euclidean'); knn.fit(FACES, LABELS)
    DISTANCE_THRESHOLD = 1300

    root_temp = tk.Tk(); screen_width = root_temp.winfo_screenwidth(); screen_height = root_temp.winfo_screenheight(); root_temp.destroy()
    WINDOW_NAME = "Pointeuse - Appuyez sur 'q' pour quitter"; cv2.namedWindow(WINDOW_NAME, cv2.WND_PROP_FULLSCREEN); cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)

    try:
        logo_orig = cv2.imread(resource_path("data/assets/logo.png"), cv2.IMREAD_UNCHANGED)
        check_icon_orig = cv2.imread(resource_path("data/assets/check.png"), cv2.IMREAD_UNCHANGED)
        
        # Redimensionnement des assets
        logo_h, logo_w, _ = logo_orig.shape
        logo_resized_w = 180
        logo_resized_h = int(logo_h * (logo_resized_w / logo_w))
        logo = cv2.resize(logo_orig, (logo_resized_w, logo_resized_h))
        logo_alpha = logo[:, :, 3] / 255.0
        logo_rgb = logo[:, :, :3]

        check_icon = cv2.resize(check_icon_orig, (64, 64))
        check_alpha = check_icon[:, :, 3] / 255.0
        check_rgb = check_icon[:, :, :3]
        assets_loaded = True
    except Exception as e:
        print(f"Erreur lors du chargement des assets : {e}")
        assets_loaded = False

    attendance_ref = db.reference('attendance')
    donnees_presence_jour = {}
    date_jour = datetime.now().strftime("%Y-%m-%d")
    try:
        enregistrements_db = attendance_ref.child(date_jour).get();
        if enregistrements_db: donnees_presence_jour = enregistrements_db
    except Exception as e:
        print(f"Avertissement: Impossible de récupérer les pointages : {e}")
        
    last_known_faces = []; frame_counter = 0; SKIP_FRAMES = 5; NO_FACE_TIMEOUT = 3; no_face_counter = 0

    welcome_message = ""; welcome_timer_start = 0; WELCOME_DURATION = 3 # secondes

    while True:
        ret, frame = video.read()
        if not ret: break

        frame_counter += 1
        
        if frame_counter % SKIP_FRAMES == 0:
            current_faces_in_frame = []

            frame_small = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5); h, w = frame_small.shape[:2]
            blob = cv2.dnn.blobFromImage(frame_small, 1.0, (300, 300), (104.0, 177.0, 123.0)); net.setInput(blob); detections = net.forward()
            for i in range(0, detections.shape[2]):
                confidence = detections[0, 0, i, 2]
                if confidence > 0.6:
                    box_small = detections[0, 0, i, 3:7] * np.array([w, h, w, h]); (startX, startY, endX, endY) = box_small.astype("int")
                    box_orig = (int(startX * 2), int(startY * 2), int(endX * 2), int(endY * 2))
                    (x, y, x2, y2) = box_orig; x, y = max(0, x), max(0, y); x2, y2 = min(frame.shape[1] - 1, x2), min(frame.shape[0] - 1, y2)
                    if x >= x2 or y >= y2: continue
                    crop_img = frame[y:y2, x:x2]; gray_crop = cv2.cvtColor(crop_img, cv2.COLOR_BGR2GRAY); resized_img = cv2.resize(gray_crop, (32, 32)).flatten().reshape(1, -1)
                    distances, indices = knn.kneighbors(resized_img); closest_distance = distances[0][0]
                    nom = "Inconnu"; color = (0, 0, 255)
                    if closest_distance < DISTANCE_THRESHOLD:
                        nom = LABELS[indices[0][0]]; color = (0, 255, 0)

                        if welcome_message == "" or not nom in welcome_message:
                           welcome_message = f"Bienvenue, {nom} !"
                           welcome_timer_start = time.time()

                        ts = datetime.now(); heure_actuelle = ts.strftime("%H:%M:%S")
                        if nom not in donnees_presence_jour:
                            donnees_pointage = {'nom': nom, 'heure_arrivee': heure_actuelle, 'heure_depart': heure_actuelle, 'duree_travail': '0 minutes'}
                            attendance_ref.child(date_jour).child(nom).set(donnees_pointage); donnees_presence_jour[nom] = donnees_pointage
                        else:
                            t_arrivee = datetime.strptime(donnees_presence_jour[nom]['heure_arrivee'], '%H:%M:%S'); t_depart = datetime.strptime(heure_actuelle, '%H:%M:%S')
                            if t_depart > t_arrivee:
                                duree = t_depart - t_arrivee; donnees_presence_jour[nom].update({'heure_depart': heure_actuelle, 'duree_travail': format_timedelta(duree)}); attendance_ref.child(date_jour).child(nom).update(donnees_presence_jour[nom])
                    current_faces_in_frame.append({'box': box_orig, 'name': nom, 'color': color})
            if current_faces_in_frame: last_known_faces = current_faces_in_frame; no_face_counter = 0
            else: no_face_counter += 1
        if no_face_counter >= NO_FACE_TIMEOUT: last_known_faces = []

        for face in last_known_faces:
            (x, y, x2, y2) = face['box']
            cv2.rectangle(frame, (x, y), (x2, y2), face['color'], 2)
            cv2.putText(frame, face['name'], (x, y - 15), cv2.FONT_HERSHEY_COMPLEX, 1, (255, 255, 255), 2)
        
        # Affichage date et heure
        now = datetime.now()
        date_str = now.strftime("%d/%m/%Y")
        time_str = now.strftime("%H:%M:%S")
        cv2.putText(frame, date_str, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(frame, time_str, (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2, cv2.LINE_AA)

        # Affichage du logo
        if assets_loaded:
            overlay_image_alpha(frame, logo_rgb, (frame.shape[1] - logo_resized_w - 20, 20), logo_alpha)

        # Affichage du message de bienvenue temporaire
        if welcome_message != "" and time.time() - welcome_timer_start < WELCOME_DURATION:
            (text_w, text_h), _ = cv2.getTextSize(welcome_message, cv2.FONT_HERSHEY_SIMPLEX, 1.5, 3)
            msg_x = (frame.shape[1] - text_w) // 2
            msg_y = frame.shape[0] - 80
            if assets_loaded: msg_x = (frame.shape[1] - text_w - check_icon.shape[1] - 10) // 2

            # Fond semi-transparent
            sub_img = frame[msg_y - text_h - 10 : msg_y + 20, msg_x - 10 : msg_x + text_w + 20]
            white_rect = np.ones(sub_img.shape, dtype=np.uint8) * 0
            res = cv2.addWeighted(sub_img, 0.5, white_rect, 0.5, 1.0)
            frame[msg_y - text_h - 10 : msg_y + 20, msg_x - 10 : msg_x + text_w + 20] = res
            
            # Texte et icône
            cv2.putText(frame, welcome_message, (msg_x, msg_y), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 0), 3, cv2.LINE_AA)
            if assets_loaded:
                overlay_image_alpha(frame, check_rgb, (msg_x + text_w + 10, msg_y - text_h), check_alpha)
        else:
            welcome_message = ""
            
        # Affichage final
        frame_fullscreen = cv2.resize(frame, (screen_width, screen_height))
        cv2.imshow(WINDOW_NAME, frame_fullscreen)
        if cv2.waitKey(1) & 0xFF == ord('q'): break

    video.release()
    cv2.destroyAllWindows()