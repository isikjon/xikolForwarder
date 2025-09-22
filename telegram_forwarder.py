import asyncio
import logging
import os
import time
from datetime import datetime
from typing import List, Optional

from telethon import TelegramClient, events
from telethon.tl.types import Message
from telethon.errors import FloodWaitError, ChatWriteForbiddenError, UserBannedInChannelError

def load_config():
    config = {}
    try:
        with open('config.env', 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    config[key.strip()] = value.strip()
    except FileNotFoundError:
        pass
    return config

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('telegram_forwarder.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class TelegramForwarder:
    def __init__(self, api_id: int, api_hash: str, phone: str, target_chat_id: str):
        self.api_id = api_id
        self.api_hash = api_hash
        self.phone = phone
        self.target_chat_id = target_chat_id
        self.client = TelegramClient('session', api_id, api_hash)
        self.forwarded_messages = set()
        self.is_running = False
        
    async def start(self):
        await self.client.start(phone=self.phone)
        logger.info("Клиент Telegram успешно запущен")
        
    async def stop(self):
        await self.client.disconnect()
        logger.info("Клиент Telegram отключен")
        
    async def get_local_photos(self) -> List[str]:
        try:
            photos = []
            for i in range(1, 5):
                photo_path = f"img/{i}.jpg"
                if os.path.exists(photo_path):
                    photos.append(photo_path)
                    logger.info(f"Найдена фотография: {photo_path}")
                else:
                    logger.warning(f"Фотография не найдена: {photo_path}")
            return photos
        except Exception as e:
            logger.error(f"Ошибка при получении локальных фотографий: {e}")
            return []
            
    async def forward_message(self, message: Message) -> bool:
        try:
            message_id = f"{message.chat_id}_{message.id}"
            if message_id in self.forwarded_messages:
                return False
                
            await self.client.forward_messages(
                entity=self.target_chat_id,
                messages=message,
                from_peer='me'
            )
            
            self.forwarded_messages.add(message_id)
            logger.info(f"Сообщение {message.id} успешно переслано в {self.target_chat_id}")
            return True
            
        except FloodWaitError as e:
            logger.warning(f"Превышен лимит запросов. Ожидание {e.seconds} секунд")
            await asyncio.sleep(e.seconds)
            return False
        except (ChatWriteForbiddenError, UserBannedInChannelError) as e:
            logger.error(f"Нет прав для отправки в целевую группу: {e}")
            return False
        except Exception as e:
            logger.error(f"Ошибка при пересылке сообщения {message.id}: {e}")
            return False
            
    async def send_new_message_with_photos(self) -> bool:
        try:
            photos = await self.get_local_photos()
            if not photos:
                logger.error("Локальные фотографии не найдены")
                return False
                
            text = """
🐇 Sifatli va sog'lom quyonlar sotuvda!
Gazalkentda joylashgan xo'jaligimizdan sizga eng yaxshi zotlardan biri — Hikol quyonlarini taklif qilamiz. Bizning quyonlarimiz sog'lom, to'liq emlangan va yaxshi parvarish qilingan. Oziqlanishi a'lo darajada bo'lib, tez o'sadi va go'shti sifatli.

🔻🔻🔻🔻🔻🔻🔻🔻🔻🔻🔻🔻🔻
Zoti: Hikol 
Jinsi: Samka/Samec 
Yoshi: 1,2,3,4,5 oygacha bor
Vaksina ishlari: Emlangan 
Xozirgi xolati: Sog'lom. Eb-ichishlari zo'r 
Manzil: Gazalkent
Narxi: Kelishamiz, Killogramgayam gaplashvuramiz, soni kop
Telefon: +998200008248
"""
            
            await self.client.send_file(
                entity=self.target_chat_id,
                file=photos,
                caption=text,
                parse_mode='html'
            )
            
            logger.info(f"Сообщение с {len(photos)} фотографиями успешно отправлено в {self.target_chat_id}")
            return True
            
        except FloodWaitError as e:
            logger.warning(f"Превышен лимит запросов. Ожидание {e.seconds} секунд")
            await asyncio.sleep(e.seconds)
            return False
        except (ChatWriteForbiddenError, UserBannedInChannelError) as e:
            logger.error(f"Нет прав для отправки в целевую группу: {e}")
            return False
        except Exception as e:
            logger.error(f"Ошибка при отправке сообщения: {e}")
            return False
            
    async def process_saved_messages(self):
        logger.info("Начинаю отправку нового сообщения с фотографиями")
        success = await self.send_new_message_with_photos()
        if success:
            logger.info("Сообщение с фотографиями успешно отправлено")
                
    async def run_forwarder(self):
        self.is_running = True
        logger.info("Запуск автоматической пересылки сообщений")
        
        while self.is_running:
            try:
                await self.process_saved_messages()
                logger.info("Ожидание 15 минут до следующей проверки")
                await asyncio.sleep(900)
            except KeyboardInterrupt:
                logger.info("Получен сигнал остановки")
                break
            except Exception as e:
                logger.error(f"Ошибка в основном цикле: {e}")
                await asyncio.sleep(60)
                
    def stop_forwarder(self):
        self.is_running = False

async def main():
    config = load_config()
    
    api_id = int(config.get('TELEGRAM_API_ID', '0'))
    api_hash = config.get('TELEGRAM_API_HASH', '')
    phone = config.get('TELEGRAM_PHONE', '')
    target_chat_id = config.get('TARGET_CHAT_ID', '')
    
    if not all([api_id, api_hash, phone, target_chat_id]):
        logger.error("Не все обязательные параметры установлены в config.env")
        logger.error("Требуются: TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_PHONE, TARGET_CHAT_ID")
        return
        
    forwarder = TelegramForwarder(api_id, api_hash, phone, target_chat_id)
    
    try:
        await forwarder.start()
        await forwarder.run_forwarder()
    except KeyboardInterrupt:
        logger.info("Остановка скрипта...")
    finally:
        forwarder.stop_forwarder()
        await forwarder.stop()

if __name__ == "__main__":
    asyncio.run(main())
