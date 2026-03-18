# notifier.py

import requests
import time
import logging
from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

def send_telegram_message(token, chat_id, message, max_retries=3):
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML"
    }
    
    for attempt in range(max_retries):
        try:
            response = requests.post(url, data=data)
            response.raise_for_status()
            return True
        except Exception as e:
            if attempt == max_retries - 1:
                logging.error(f"Failed to send Telegram message after {max_retries} attempts: {str(e)}")
                raise
            logging.warning(f"Attempt {attempt + 1} failed: {str(e)}")
            time.sleep(2 ** attempt)  # 指数退避

def send_telegram_photo(token, chat_id, photo_path, caption=None, max_retries=3):
    url = f"https://api.telegram.org/bot{token}/sendPhoto"
    
    for attempt in range(max_retries):
        try:
            with open(photo_path, 'rb') as photo:
                files = {'photo': photo}
                data = {
                    "chat_id": chat_id,
                    "caption": caption,
                    "parse_mode": "HTML"
                }
                response = requests.post(url, files=files, data=data)
                response.raise_for_status()
                return True
        except Exception as e:
            if attempt == max_retries - 1:
                logging.error(f"Failed to send Telegram photo after {max_retries} attempts: {str(e)}")
                raise
            logging.warning(f"Attempt {attempt + 1} failed: {str(e)}")
            time.sleep(2 ** attempt)  # 指数退避
