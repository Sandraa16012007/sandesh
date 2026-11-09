"""
Custom exceptions for authentication in SANDESH.
Ensures machine-readable error codes matching PRD Section 10.1 & 10.3.
"""
from rest_framework import status
from rest_framework.exceptions import APIException


class AccountPending(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Your account is pending administrator approval."
    default_code = "account_pending"


class AccountInvited(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Your account is invited. Please activate your account via the invitation link."
    default_code = "account_pending"


class AccountDeactivated(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Your account has been deactivated. Please contact an administrator."
    default_code = "account_deactivated"


class AccountLocked(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Account is locked due to too many failed login attempts. Please try again later."
    default_code = "account_locked"


class InvalidCredentials(APIException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "Invalid email or password."
    default_code = "invalid_credentials"


class TokenNotValid(APIException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "Token is invalid or expired."
    default_code = "token_not_valid"

