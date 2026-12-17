import base64
from datetime import datetime
import requests
from requests.auth import HTTPBasicAuth
from django.conf import settings
from requests.exceptions import RequestException, Timeout, ConnectionError


def get_access_token():
    url = f"{settings.MPESA_BASE_URL}/oauth/v1/generate?grant_type=client_credentials"
    try:
        response = requests.get(
            url,
            auth=HTTPBasicAuth(
                settings.MPESA_CONSUMER_KEY, settings.MPESA_CONSUMER_SECRET
            ),
            timeout=10,
        )
    except Timeout as e:
        raise Exception(f"M-Pesa access token request timed out: {str(e)}")
    except ConnectionError as e:
        raise Exception(f"M-Pesa access token connection error: {str(e)}")
    except RequestException as e:
        raise Exception(f"M-Pesa access token network error: {str(e)}")

    if response.status_code != 200:
        raise Exception(f"Failed to get M-Pesa access token: {response.text}")

    try:
        data = response.json()
    except ValueError as e:
        raise Exception(
            f"Invalid JSON response from M-Pesa access token endpoint: {str(e)}"
        )

    token = data.get("access_token")
    if not token:
        raise Exception("No access token returned by M-Pesa.")
    return token


def lipa_na_mpesa_online(phone_number, amount):
    access_token = get_access_token()
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")

    password_str = f"{settings.MPESA_SHORTCODE}{settings.MPESA_PASSKEY}{timestamp}"
    password = base64.b64encode(password_str.encode()).decode()

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }

    payload = {
        "BusinessShortCode": settings.MPESA_SHORTCODE,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": "CustomerPayBillOnline",
        "Amount": amount,
        "PartyA": phone_number,
        "PartyB": settings.MPESA_SHORTCODE,
        "PhoneNumber": phone_number,
        "CallBackURL": settings.CALLBACK_URL,
        "AccountReference": "AjiriNow",
        "TransactionDesc": "Subscription",
    }

    try:
        response = requests.post(
            f"{settings.MPESA_BASE_URL}/mpesa/stkpush/v1/processrequest",
            headers=headers,
            json=payload,
            timeout=15,
        )
    except Timeout as e:
        raise Exception(f"M-Pesa STK push request timed out: {str(e)}")
    except ConnectionError as e:
        raise Exception(f"M-Pesa STK push connection error: {str(e)}")
    except RequestException as e:
        raise Exception(f"M-Pesa STK push network error: {str(e)}")

    if response.status_code != 200:
        raise Exception(f"STK Push failed: {response.text}")

    try:
        return response.json()
    except ValueError as e:
        raise Exception(
            f"Invalid JSON response from M-Pesa STK push endpoint: {str(e)}"
        )
