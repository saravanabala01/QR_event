"""Create the initial admin (and optionally an organizer) from env vars.

Usage:
    set ADMIN_USERNAME=admin
    set ADMIN_PASSWORD=a-strong-password
    python create_admin.py

Never hardcode credentials in this file.
"""

import os

from dotenv import load_dotenv

load_dotenv('.env')

from app import create_app
from app.services.auth_service import create_user, get_user_by_username


def main():
    app = create_app()
    with app.app_context():
        name = os.environ.get('ADMIN_USERNAME', '').strip()
        password = os.environ.get('ADMIN_PASSWORD', '').strip()
        if name and password:
            if get_user_by_username(name) is None:
                create_user(name, password, 'admin')
                print('Admin created:', name)
            else:
                print('Admin already exists:', name)
        else:
            print('Skipped admin: set ADMIN_USERNAME and ADMIN_PASSWORD.')

        oname = os.environ.get('ORGANIZER_USERNAME', '').strip()
        opw = os.environ.get('ORGANIZER_PASSWORD', '').strip()
        if oname and opw:
            if get_user_by_username(oname) is None:
                create_user(oname, opw, 'organizer')
                print('Organizer created:', oname)
            else:
                print('Organizer already exists:', oname)
        else:
            print('Skipped organizer: set ORGANIZER_USERNAME and ORGANIZER_PASSWORD.')

if __name__ == '__main__':
    main()
