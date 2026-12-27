from rest_framework_simplejwt.tokens import AccessToken


def issue_access_token(user) -> str:
    token = AccessToken.for_user(user)
    token["role"] = user.role
    return str(token)
