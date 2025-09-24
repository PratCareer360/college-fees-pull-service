from django.conf import settings
from users.models import User

class EmailAuthBackend(object):
    """
    A custom authentication backend. Allows users to log in using their email address.
    """

    def authenticate(self, email=None, password=None, phone_number=None):
        """
        Authentication method
        """
        try:
            if email:
                user = User.objects.get(email=email)
            elif phone_number:
                user = User.objects.filter(phone_number=phone_number).last()
            else:
                user = None
                #We dont have email or phone here

            if not user:
                return None

            if user.check_password(password):
                return user
        except User.DoesNotExist:
            return None

    def get_user(self, user_id):
        try:
            user = User.objects.get(pk=user_id)
            if user.is_active:
                return user
            return None
        except User.DoesNotExist:
            return None