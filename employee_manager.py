import os
import pickle
import numpy as np
import shutil

DATA_DIR = 'data'
FACES_PKL = os.path.join(DATA_DIR, 'faces_data.pkl')
NAMES_PKL = os.path.join(DATA_DIR, 'names.pkl')
PHOTOS_DIR = os.path.join(DATA_DIR, 'employee_photos')

def load_employees():
    """Charge la liste des noms uniques d'employés."""
    if not os.path.exists(NAMES_PKL):
        return []
    
    with open(NAMES_PKL, 'rb') as f:
        labels = pickle.load(f)
    
    # Retourne une liste de noms uniques en conservant l'ordre
    unique_names = sorted(list(set(labels)))
    return unique_names

def delete_employee(name_to_delete):
    """Supprime un employé des fichiers de données et sa photo."""
    if not os.path.exists(NAMES_PKL) or not os.path.exists(FACES_PKL):
        return False

    with open(NAMES_PKL, 'rb') as f:
        labels = pickle.load(f)
    with open(FACES_PKL, 'rb') as f:
        faces = pickle.load(f)
    
    labels = list(labels)
    
    indices_to_delete = [i for i, name in enumerate(labels) if name == name_to_delete]

    if not indices_to_delete:
        return False

    new_faces = np.delete(faces, indices_to_delete, axis=0)
    new_labels = [label for i, label in enumerate(labels) if i not in indices_to_delete]

    with open(FACES_PKL, 'wb') as f:
        pickle.dump(new_faces, f)
    with open(NAMES_PKL, 'wb') as f:
        pickle.dump(new_labels, f)

    photo_path = os.path.join(PHOTOS_DIR, f"{name_to_delete}.jpg")
    if os.path.exists(photo_path):
        os.remove(photo_path)
        
    return True

def delete_all_employees():
    """Supprime tous les employés et leurs données."""
    if os.path.exists(FACES_PKL):
        os.remove(FACES_PKL)
    if os.path.exists(NAMES_PKL):
        os.remove(NAMES_PKL)
    if os.path.exists(PHOTOS_DIR):
        shutil.rmtree(PHOTOS_DIR)
    
    # Recréer le dossier photo vide pour les futurs enregistrements
    os.makedirs(PHOTOS_DIR, exist_ok=True)
    return True