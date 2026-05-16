import os
import uuid

from flask import current_app
from PIL import Image as PILImage
from werkzeug.utils import secure_filename


def identity_file_allowed(filename):
    return (
        '.' in filename
        and filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']
    )


def save_identity_file(file, user_id, side):
    ext = os.path.splitext(secure_filename(file.filename))[1].lower()
    unique_name = f"user_{user_id}_{side}_{uuid.uuid4().hex[:10]}{ext}"
    filepath = os.path.join(current_app.config['IDENTITY_DOCUMENT_FOLDER'], unique_name)
    file.seek(0)
    image = PILImage.open(file)
    if image.mode not in ('RGB', 'RGBA'):
        image = image.convert('RGB')
    if ext in ('.jpg', '.jpeg') and image.mode != 'RGB':
        image = image.convert('RGB')
    image.thumbnail((1800, 1800))
    image.save(filepath, optimize=True, quality=88)
    return unique_name


def delete_identity_file(filename):
    if not filename:
        return
    filepath = os.path.join(current_app.config['IDENTITY_DOCUMENT_FOLDER'], filename)
    if os.path.exists(filepath):
        os.remove(filepath)
