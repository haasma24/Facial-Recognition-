import customtkinter as ctk
from tkinter import simpledialog
from CTkMessagebox import CTkMessagebox
from collect_faces import collect_new_face
from recognize_faces import start_recognition
import employee_manager as em
import threading
import os
from PIL import Image
import firebase_admin 
from firebase_admin import db

# --- Configuration globale du thème ---
ctk.set_appearance_mode("light")      
ctk.set_default_color_theme("blue")   

ADMIN_PASSWORD = "admin" 

def check_firebase_connection():
    """Tente une lecture simple pour vérifier la connexion à Firebase."""
    if not firebase_admin._apps:
        return False
    try:
    
        db.reference('/').get(shallow=True)
        return True
    except Exception as e:
        print(f"Erreur de connexion Firebase : {e}")
        return False

class MainApplication(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Horizon Industrie - Système de Pointage")
        self.geometry("1000x600")
        self.minsize(900, 500)

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        self.recognition_thread = None
        self.recognition_running = False
        
        # --- Sidebar ---
        self.sidebar_frame = ctk.CTkFrame(self, width=200, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nswe")
        self.sidebar_frame.grid_rowconfigure(5, weight=1)

        sidebar_title = ctk.CTkLabel(self.sidebar_frame, text="Horizon Industrie", font=("Segoe UI", 20, "bold"))
        sidebar_title.pack(pady=(30, 10))
        sidebar_subtitle = ctk.CTkLabel(self.sidebar_frame, text="Pointage Facial", font=("Segoe UI", 14))
        sidebar_subtitle.pack(pady=(0, 30))

        self.register_btn = ctk.CTkButton(self.sidebar_frame, text="➕ Enregistrer Employé", command=self.register_employee, width=180, height=40, fg_color="#4CAF50", hover_color="#45a049")
        self.register_btn.pack(pady=10)

        self.attendance_btn = ctk.CTkButton(self.sidebar_frame, text="📸 Démarrer Pointeuse", command=self.start_attendance_threaded, width=180, height=40, fg_color="#2196F3", hover_color="#1976D2")
        self.attendance_btn.pack(pady=10)

        self.manage_btn = ctk.CTkButton(self.sidebar_frame, text="👥 Gérer Employés", command=self.manage_employees_view_with_auth, width=180, height=40)
        self.manage_btn.pack(pady=10)

        self.theme_switch = ctk.CTkSwitch(self.sidebar_frame, text="Mode sombre", command=self.toggle_theme)
        self.theme_switch.pack(side="bottom", pady=30)

        # --- Contenu principal ---
        self.content_frame = ctk.CTkFrame(self, corner_radius=20)
        self.content_frame.grid(row=0, column=1, sticky="nswe", padx=20, pady=20)

        self.show_welcome_view()

    # --- NOUVEAU : Logique de mot de passe ---
    def check_admin_password(self):
        """Demande le mot de passe admin et vérifie sa validité."""
        password = simpledialog.askstring("Accès Administrateur", "Veuillez entrer le mot de passe :", parent=self, show='*')
        if password == ADMIN_PASSWORD:
            return True
        elif password is not None: # Si l'utilisateur a entré un mdp mais qu'il est faux
            CTkMessagebox(title="Erreur", message="Mot de passe incorrect.", icon="cancel")
        return False

    def clear_content_frame(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()

    def show_welcome_view(self):
        self.clear_content_frame()
        # ... (contenu de la fonction inchangé) ...
        self.content_frame.grid_columnconfigure(0, weight=1)
        self.content_frame.grid_rowconfigure(0, weight=1)
        welcome_label = ctk.CTkLabel(self.content_frame, text="Bienvenue 👋", font=("Segoe UI", 28, "bold"))
        welcome_label.pack(pady=20)
        info_label = ctk.CTkLabel(self.content_frame, text="Utilisez le menu de gauche pour gérer les employés et lancer la pointeuse.", font=("Segoe UI", 16), wraplength=600)
        info_label.pack(pady=10)
        footer_label = ctk.CTkLabel(self.content_frame, text="Astuce : Appuyez sur 'q' pour arrêter la caméra.", font=("Segoe UI", 12))
        footer_label.pack(side="bottom", pady=20)
    
    # --- MODIFIÉ : Ajout de la vérification de mot de passe ---
    def manage_employees_view_with_auth(self):
        if self.check_admin_password():
            self.show_employee_list_view()

    def show_employee_list_view(self):
        # ... (contenu de la fonction inchangé) ...
        self.clear_content_frame()
        employees = em.load_employees()
        header_frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        header_frame.pack(fill="x", padx=20, pady=(10,0))
        title_label = ctk.CTkLabel(header_frame, text="Gestion des Employés", font=("Segoe UI", 24, "bold"))
        title_label.pack(side="left")
        if employees:
             delete_all_btn = ctk.CTkButton(header_frame, text="Supprimer Tout", command=self.confirm_delete_all, fg_color="#D32F2F", hover_color="#B71C1C")
             delete_all_btn.pack(side="right")
        if not employees:
            center_frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
            center_frame.pack(expand=True)
            no_employee_label = ctk.CTkLabel(center_frame, text="Il n'y a pas encore d'employé enregistré.", font=("Segoe UI", 20, "bold"))
            no_employee_label.pack(pady=(0, 10))
            call_to_action_label = ctk.CTkLabel(center_frame, text="Commencez par ajouter votre premier employé en cliquant sur le bouton ci-dessous.", font=("Segoe UI", 14))
            call_to_action_label.pack(pady=(0, 20))
            add_first_employee_btn = ctk.CTkButton(center_frame, text="➕ Enregistrer un Employé", command=self.register_employee, width=220, height=40, font=("Segoe UI", 14, "bold"), fg_color="#4CAF50", hover_color="#45a049")
            add_first_employee_btn.pack()
            return
        scrollable_frame = ctk.CTkScrollableFrame(self.content_frame, label_text="Employés Enregistrés")
        scrollable_frame.pack(fill="both", expand=True, padx=20, pady=20)
        for name in employees:
            emp_frame = ctk.CTkFrame(scrollable_frame)
            emp_frame.pack(fill="x", pady=5, padx=5)
            emp_frame.grid_columnconfigure(1, weight=1)
            photo_path = f"data/employee_photos/{name}.jpg"
            if os.path.exists(photo_path):
                img = Image.open(photo_path)
                photo = ctk.CTkImage(light_image=img, dark_image=img, size=(64, 64))
                img_label = ctk.CTkLabel(emp_frame, image=photo, text="")
                img_label.grid(row=0, column=0, padx=10, pady=10)
            name_label = ctk.CTkLabel(emp_frame, text=name, font=("Segoe UI", 16))
            name_label.grid(row=0, column=1, padx=10, pady=5, sticky="w")
            delete_btn = ctk.CTkButton(emp_frame, text="Supprimer", fg_color="#F44336", hover_color="#C62828", command=lambda n=name: self.confirm_delete_employee(n))
            delete_btn.grid(row=0, column=2, padx=10, pady=5)

    def confirm_delete_employee(self, name):
        # ... (contenu de la fonction inchangé) ...
        msg = CTkMessagebox(title="Confirmer la suppression", message=f"Voulez-vous vraiment supprimer l'employé '{name}' ?\nCette action est irréversible.", icon="warning", option_1="Annuler", option_2="Supprimer")
        if msg.get() == "Supprimer":
            if em.delete_employee(name):
                CTkMessagebox(title="Succès", message=f"L'employé '{name}' a été supprimé avec succès.")
                self.show_employee_list_view()
            else:
                CTkMessagebox(title="Erreur", message="La suppression a échoué.", icon="cancel")
    
    def confirm_delete_all(self):
        # ... (contenu de la fonction inchangé) ...
        msg = CTkMessagebox(title="ATTENTION", message="Voulez-vous vraiment supprimer TOUS les employés ?\nToutes les données de reconnaissance et les photos seront perdues de manière définitive.", icon="warning", option_1="Annuler", option_2="TOUT SUPPRIMER")
        if msg.get() == "TOUT SUPPRIMER":
            if em.delete_all_employees():
                CTkMessagebox(title="Succès", message="Tous les employés ont été supprimés.")
                self.show_employee_list_view()
            else:
                CTkMessagebox(title="Erreur", message="Une erreur est survenue lors de la suppression.", icon="cancel")
    
    # --- MODIFIÉ : Ajout de la vérification de mot de passe ---
    def register_employee(self):
        if self.check_admin_password():
            name = simpledialog.askstring("Nouvel Employé", "Nom complet : ", parent=self)
            if name and name.strip():
                collect_thread = threading.Thread(target=collect_new_face, args=(name.strip(),), daemon=True)
                collect_thread.start()
            elif name is not None:
                CTkMessagebox(title="Erreur", message="Le nom ne peut pas être vide.", icon="cancel")

    # --- MODIFIÉ : Ajout de la vérification de connexion ---
    def start_attendance_threaded(self):
        if self.recognition_running:
            CTkMessagebox(title="Info", message="La pointeuse est déjà en cours d'exécution.", icon="info")
            return
        if not os.path.exists('data/names.pkl'):
            CTkMessagebox(title="Erreur", message="Aucune donnée faciale trouvée ⚠️\nVeuillez enregistrer au moins un employé.", icon="warning")
            return
        
        # NOUVELLE VÉRIFICATION DE CONNEXION
        if not check_firebase_connection():
            CTkMessagebox(title="Erreur de Connexion", 
                          message="Impossible de se connecter à la base de données Firebase.\n\nVérifiez votre connexion internet.\nLe mode hors ligne n'est pas supporté.", 
                          icon="cancel")
            return

        self.recognition_thread = threading.Thread(target=self.run_recognition_logic, daemon=True)
        self.recognition_thread.start()

    def run_recognition_logic(self):
        # ... (contenu de la fonction inchangé) ...
        self.recognition_running = True
        self.attendance_btn.configure(state="disabled", text="Pointeuse en cours...")
        try:
            start_recognition()
        except Exception as e:
            CTkMessagebox(title="Erreur de reconnaissance", message=f"Une erreur inattendue est survenue : {e}", icon="cancel")
        finally:
            self.recognition_running = False
            self.attendance_btn.configure(state="normal", text="📸 Démarrer Pointeuse")

    def toggle_theme(self):
        # ... (contenu de la fonction inchangé) ...
        if ctk.get_appearance_mode() == "Light":
            ctk.set_appearance_mode("dark")
            self.theme_switch.configure(text="Mode clair")
        else:
            ctk.set_appearance_mode("light")
            self.theme_switch.configure(text="Mode sombre")

if __name__ == "__main__":
    if not os.path.exists('data'):
        os.makedirs('data')
    app = MainApplication()
    app.mainloop()